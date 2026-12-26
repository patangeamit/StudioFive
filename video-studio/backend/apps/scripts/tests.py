import json
import os
from unittest.mock import MagicMock, patch
import httpx
from django.test import TestCase
from rest_framework.test import APIClient
from apps.jobs.models import GenerationJob
from apps.projects.models import Project
from apps.providers.management.commands.seed_defaults import Command as SeedCommand
from apps.providers.models import ProviderConfiguration
from apps.scripts.models import ScriptSection
from apps.scripts.services import execute_script_generation_job
from core.ai import (
    GeminiProvider,
    LLMConfigError,
    LLMRequest,
    LLMResponseValidationError,
    generate_structured_output,
)
from core.ai.schemas import GeneratedScript


def _fake_httpx_response(status_code: int, payload: dict) -> httpx.Response:
    request = httpx.Request("POST", "https://example.test/api")
    return httpx.Response(status_code=status_code, json=payload, request=request)


class Phase2AIIntegrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        SeedCommand().handle()
        self.project = Project.objects.create(
            title="Understanding Redis Internals",
            description="Single-threaded event loop, data structures, and persistence.",
            language="hinglish",
            target_duration_seconds=300,
        )
        # Activate Gemini with a user-configured model name for tests
        ProviderConfiguration.objects.filter(category="llm").update(is_active=False)
        self.gemini_cfg = ProviderConfiguration.objects.get(
            category="llm", provider_id="gemini"
        )
        self.gemini_cfg.is_active = True
        self.gemini_cfg.model_name = "test-gemini-model"
        self.gemini_cfg.save()

    def test_gemini_uses_header_auth_and_skips_thought_parts(self):
        provider = GeminiProvider()
        fake_response = _fake_httpx_response(
            200,
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": "internal thought", "thought": True},
                                {"text": '{"ok": true}'},
                            ]
                        }
                    }
                ],
                "usageMetadata": {"totalTokenCount": 42},
            },
        )
        mock_client = MagicMock()
        mock_client.__enter__.return_value.post.return_value = fake_response

        with patch("core.ai.providers.httpx.Client", return_value=mock_client):
            resp = provider.generate(
                LLMRequest(
                    system_prompt="Return JSON.",
                    user_prompt="Ping",
                    model_name="models/test-gemini-model",
                    temperature=0.2,
                    json_mode=True,
                ),
                endpoint_url="https://generativelanguage.googleapis.com/v1beta",
                api_key="AIza-fake-test-key",
            )

        self.assertEqual(resp.text, '{"ok": true}')
        called_args, called_kwargs = mock_client.__enter__.return_value.post.call_args
        self.assertNotIn("AIza-fake-test-key", called_args[0])
        self.assertEqual(called_args[0], "https://generativelanguage.googleapis.com/v1beta/models/test-gemini-model:generateContent")
        self.assertEqual(called_kwargs["headers"]["x-goog-api-key"], "AIza-fake-test-key")
        self.assertEqual(
            called_kwargs["json"]["generationConfig"]["responseMimeType"],
            "application/json",
        )

    def test_gemini_missing_key_raises_config_error(self):
        provider = GeminiProvider()
        with self.assertRaises(LLMConfigError):
            provider.generate(
                LLMRequest(system_prompt="", user_prompt="hi", model_name="test-model"),
                endpoint_url="https://generativelanguage.googleapis.com/v1beta",
                api_key="",
            )

    def test_structured_output_repair_retry_succeeds(self):
        bad_text = '{"sections": [{"title": "Short"}]}'
        good_text = json.dumps(
            {
                "sections": [
                    {
                        "title": "Why Redis Is Fast",
                        "content": "Redis memory mein data rakhta hai aur single-threaded event loop se low latency deta hai.",
                        "estimated_duration_seconds": 45,
                        "key_concepts": ["in-memory", "event loop"],
                        "explanation_objectives": ["Explain single-threaded throughput"],
                    }
                ]
            }
        )
        fake_responses = [
            MagicMock(text=bad_text, usage=None),
            MagicMock(text=good_text, usage={"tokens": 100}),
        ]
        mock_provider = MagicMock()
        mock_provider.generate.side_effect = fake_responses

        with patch("core.ai.service.get_llm_provider", return_value=mock_provider):
            with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
                parsed, meta = generate_structured_output(
                    config=self.gemini_cfg,
                    system_prompt="sys",
                    user_prompt="usr",
                    schema_cls=GeneratedScript,
                    max_repair_attempts=2,
                )

        self.assertEqual(len(parsed.sections), 1)
        self.assertEqual(meta["attempts"], 2)

    def test_structured_output_fails_after_bounded_retries(self):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = MagicMock(text="not json at all", usage=None)

        with patch("core.ai.service.get_llm_provider", return_value=mock_provider):
            with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
                with self.assertRaises(LLMResponseValidationError):
                    generate_structured_output(
                        config=self.gemini_cfg,
                        system_prompt="sys",
                        user_prompt="usr",
                        schema_cls=GeneratedScript,
                        max_repair_attempts=1,
                    )
        self.assertEqual(mock_provider.generate.call_count, 2)

    def test_generate_edit_overwrite_guard_and_approve_script_flow(self):
        valid_script = {
            "sections": [
                {
                    "title": "Core Architecture",
                    "content": "Aaj hum dekhenge ki Redis single-threaded hote hue bhi millions of ops handle kaise karta hai.",
                    "estimated_duration_seconds": 60,
                    "key_concepts": ["event loop", "I/O multiplexing"],
                    "explanation_objectives": ["Contrast blocking vs non-blocking I/O"],
                },
                {
                    "title": "Persistence Modes",
                    "content": "RDB snapshots aur AOF logs durability ke beech alag trade-offs dete hain.",
                    "estimated_duration_seconds": 90,
                    "key_concepts": ["RDB", "AOF"],
                    "explanation_objectives": ["Choose between RDB and AOF"],
                },
            ]
        }

        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}):
            # Queue full generation job
            gen_resp = self.client.post(
                f"/api/projects/{self.project.id}/generate-script/",
                {},
                format="json",
            )
            self.assertEqual(gen_resp.status_code, 202)
            job_id = gen_resp.json()["id"]
            job = GenerationJob.objects.get(pk=job_id)

            mock_provider = MagicMock()
            mock_provider.generate.return_value = MagicMock(
                text=json.dumps(valid_script), usage={"totalTokenCount": 250}
            )
            with patch("core.ai.service.get_llm_provider", return_value=mock_provider):
                execute_script_generation_job(job)

            job.refresh_from_db()
            self.assertEqual(job.status, GenerationJob.Status.COMPLETED)
            self.assertEqual(job.progress, 100)

            script_resp = self.client.get(f"/api/projects/{self.project.id}/script/")
            self.assertEqual(script_resp.status_code, 200)
            sections = script_resp.json()["sections"]
            self.assertEqual(len(sections), 2)
            self.assertEqual(script_resp.json()["total_duration_seconds"], 150.0)

            # Overwrite guard rejects accidental full regen without confirmation
            blocked = self.client.post(
                f"/api/projects/{self.project.id}/generate-script/",
                {},
                format="json",
            )
            self.assertEqual(blocked.status_code, 409)

            # Single-section regen preserves the other section
            sec1_id = sections[0]["id"]
            sec2_before = sections[1]["content"]
            regen_resp = self.client.post(
                f"/api/projects/{self.project.id}/generate-script/",
                {"section_id": sec1_id, "instructions": "Add analogy"},
                format="json",
            )
            self.assertEqual(regen_resp.status_code, 202)
            regen_job = GenerationJob.objects.get(pk=regen_resp.json()["id"])
            mock_provider.generate.return_value = MagicMock(
                text=json.dumps(
                    {
                        "section": {
                            "title": "Core Architecture (Revised)",
                            "content": "Socho ek super-fast barista jo I/O multiplexing ke through orders serve karta hai.",
                            "estimated_duration_seconds": 55,
                            "key_concepts": ["epoll", "event loop"],
                            "explanation_objectives": ["Use simple analogy"],
                        }
                    }
                ),
                usage=None,
            )
            with patch("core.ai.service.get_llm_provider", return_value=mock_provider):
                execute_script_generation_job(regen_job)

            updated_sections = list(self.project.script_sections.order_by("position"))
            self.assertEqual(updated_sections[0].title, "Core Architecture (Revised)")
            self.assertEqual(updated_sections[1].content, sec2_before)

            # Reorder + edit via PATCH
            reordered = [
                {
                    "id": str(updated_sections[1].id),
                    "title": updated_sections[1].title,
                    "content": "Updated persistence narration.",
                    "estimated_duration_seconds": 80,
                    "key_concepts": ["RDB"],
                    "explanation_objectives": [],
                    "position": 0,
                },
                {
                    "title": "Summary",
                    "content": "Toh Redis ki speed architecture se aati hai, magic se nahi.",
                    "estimated_duration_seconds": 25,
                    "key_concepts": ["recap"],
                    "explanation_objectives": [],
                    "position": 1,
                },
            ]
            patch_resp = self.client.patch(
                f"/api/projects/{self.project.id}/script/",
                {"sections": reordered},
                format="json",
            )
            self.assertEqual(patch_resp.status_code, 200)
            self.assertEqual(len(patch_resp.json()["sections"]), 2)
            self.assertEqual(patch_resp.json()["sections"][0]["title"], "Persistence Modes")
            self.assertEqual(patch_resp.json()["sections"][1]["title"], "Summary")

            # Approve script moves project to storyboard stage
            approve_resp = self.client.post(f"/api/projects/{self.project.id}/approve-script/")
            self.assertEqual(approve_resp.status_code, 200)
            self.project.refresh_from_db()
            self.assertEqual(self.project.status, Project.Status.SCRIPT_READY)
            self.assertEqual(self.project.current_stage, Project.Stage.STORYBOARD)

    def test_settings_test_llm_endpoint(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}):
            with patch(
                "core.ai.providers.GeminiProvider.test_connection",
                return_value={"ok": True, "provider_id": "gemini", "model_name": "test-gemini-model", "reply": '{"ok": true}'},
            ):
                resp = self.client.post(
                    "/api/settings/test-llm/",
                    {"provider_id": "gemini", "model_name": "test-gemini-model"},
                    format="json",
                )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["ok"])

        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            fail_resp = self.client.post(
                "/api/settings/test-llm/",
                {"provider_id": "gemini", "model_name": "test-gemini-model"},
                format="json",
            )
        self.assertEqual(fail_resp.status_code, 400)

    def test_manual_provider_prompt_and_fenced_json_import(self):
        # Switch active LLM to manual
        ProviderConfiguration.objects.filter(category="llm").update(is_active=False)
        manual_cfg = ProviderConfiguration.objects.get(category="llm", provider_id="manual")
        manual_cfg.is_active = True
        manual_cfg.save()

        # Automated generate-script rejects manual mode cleanly
        auto_resp = self.client.post(
            f"/api/projects/{self.project.id}/generate-script/",
            {},
            format="json",
        )
        self.assertEqual(auto_resp.status_code, 400)

        # Build combined prompt (system + user)
        prompt_resp = self.client.post(
            f"/api/projects/{self.project.id}/script/manual-prompt/",
            {"instructions": "Include a cache stampede example."},
            format="json",
        )
        self.assertEqual(prompt_resp.status_code, 200)
        prompt_data = prompt_resp.json()
        self.assertEqual(prompt_data["mode"], "full")
        self.assertIn("SYSTEM INSTRUCTIONS", prompt_data["combined_prompt"])
        self.assertIn("cache stampede", prompt_data["combined_prompt"])
        self.assertIn("Understanding Redis Internals", prompt_data["combined_prompt"])

        # Reject invalid pasted JSON with readable error
        bad_import = self.client.post(
            f"/api/projects/{self.project.id}/script/manual-import/",
            {"raw_response": '{"sections": [{"title": "X"}]}'},
            format="json",
        )
        self.assertEqual(bad_import.status_code, 400)
        self.assertIn("Invalid script JSON", bad_import.json()["error"]["message"])

        # Accept markdown-fenced valid JSON
        fenced_payload = """Here is the script:
```json
{
  "sections": [
    {
      "title": "Cache Stampede Problem",
      "content": "Jab ek hot key expire hoti hai toh hazaron requests ek saath database hit karti hain.",
      "estimated_duration_seconds": 50,
      "key_concepts": ["cache stampede", "TTL"],
      "explanation_objectives": ["Show why synchronized expiry hurts latency"]
    }
  ]
}
```"""
        good_import = self.client.post(
            f"/api/projects/{self.project.id}/script/manual-import/",
            {"raw_response": fenced_payload},
            format="json",
        )
        self.assertEqual(good_import.status_code, 200)
        self.assertEqual(good_import.json()["section_count"], 1)
        sec_id = good_import.json()["sections"][0]["id"]

        # Overwrite guard on full re-import
        overwrite_blocked = self.client.post(
            f"/api/projects/{self.project.id}/script/manual-import/",
            {"raw_response": fenced_payload},
            format="json",
        )
        self.assertEqual(overwrite_blocked.status_code, 409)

        # Single-section manual prompt + import
        sec_prompt = self.client.post(
            f"/api/projects/{self.project.id}/script/manual-prompt/",
            {"section_id": sec_id},
            format="json",
        )
        self.assertEqual(sec_prompt.status_code, 200)
        self.assertEqual(sec_prompt.json()["mode"], "section")

        sec_import = self.client.post(
            f"/api/projects/{self.project.id}/script/manual-import/",
            {
                "section_id": sec_id,
                "raw_response": json.dumps(
                    {
                        "section": {
                            "title": "Cache Stampede Fix",
                            "content": "Mutex locking aur jittered TTL se database spike easily control ho jata hai.",
                            "estimated_duration_seconds": 60,
                            "key_concepts": ["mutex", "jitter"],
                            "explanation_objectives": ["Compare locking vs request coalescing"],
                        }
                    }
                ),
            },
            format="json",
        )
        self.assertEqual(sec_import.status_code, 200)
        self.assertEqual(sec_import.json()["sections"][0]["title"], "Cache Stampede Fix")

    def test_manual_import_sanitizes_html_entities_and_markdown_backslashes(self):
        dirty_payload = (
            "```json\n"
            "{\\\n"
            '  &#x20;"sections":&#x20;[\n'
            "    {\n"
            '      "title": "Database&#x20;Indexing\\_Basics",\n'
            '      "content": "B\\-Tree index se lookup O\\(log n\\) ho jata hai aur full table scan avoid hota hai.",\\\n'
            '      "estimated_duration_seconds": 55,&#x20;\n'
            '      "key_concepts": \\["B-Tree", "lookup"\\],\n'
            '      "explanation_objectives": ["Explain index vs full scan"]\n'
            "    }\n"
            "  ]\n"
            "}\\\n"
            "```"
        )
        resp = self.client.post(
            f"/api/projects/{self.project.id}/script/manual-import/",
            {"raw_response": dirty_payload},
            format="json",
        )
        self.assertEqual(resp.status_code, 200, resp.content.decode())
        sec = resp.json()["sections"][0]
        self.assertNotIn("&#x20;", sec["title"])
        self.assertEqual(sec["title"], "DatabaseIndexing_Basics")
        self.assertNotIn("\\-", sec["content"])
        self.assertIn("B-Tree", sec["content"])
        self.assertEqual(sec["key_concepts"], ["B-Tree", "lookup"])

    def test_manual_import_reports_clear_syntax_and_type_errors(self):
        # Broken JSON syntax with line/column detail
        syntax_resp = self.client.post(
            f"/api/projects/{self.project.id}/script/manual-import/",
            {"raw_response": '{\n  "sections": [\n    {"title": "Unclosed"\n  ]\n}'},
            format="json",
        )
        self.assertEqual(syntax_resp.status_code, 400)
        msg = syntax_resp.json()["error"]["message"]
        self.assertIn("Invalid JSON syntax", msg)
        self.assertIn("Line ", msg)

        # Wrong top-level type (array instead of object)
        array_resp = self.client.post(
            f"/api/projects/{self.project.id}/script/manual-import/",
            {"raw_response": '[{"title": "Wrong shape"}]'},
            format="json",
        )
        self.assertEqual(array_resp.status_code, 400)
        self.assertIn("top-level JSON object", array_resp.json()["error"]["message"])

        # Empty after stripping &#x20;
        empty_resp = self.client.post(
            f"/api/projects/{self.project.id}/script/manual-import/",
            {"raw_response": "&#x20; &#x20; \\"},
            format="json",
        )
        self.assertEqual(empty_resp.status_code, 400)
        self.assertIn("empty", empty_resp.json()["error"]["message"].lower())
