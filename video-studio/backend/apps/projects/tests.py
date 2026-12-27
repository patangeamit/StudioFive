import os
import tempfile
from pathlib import Path
from unittest.mock import patch
from django.db import connection
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from apps.jobs.models import GenerationJob
from apps.jobs.services import claim_next_pending_job
from apps.providers.management.commands.seed_defaults import Command as SeedCommand
from apps.providers.models import ProviderConfiguration
from core.paths import PathTraversalError, resolve_storage_path
from core.tts import SynthesisRequest, TTSUnavailableError, build_default_tts_registry
from .models import Project


class Phase1BackendTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        SeedCommand().handle()
        self.temp_storage = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_storage.cleanup)

    def test_sqlite_wal_pragmas_enabled(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-only pragma test")
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA journal_mode;")
            mode = cursor.fetchone()[0].lower()
            cursor.execute("PRAGMA busy_timeout;")
            timeout = cursor.fetchone()[0]
            cursor.execute("PRAGMA foreign_keys;")
            fk = cursor.fetchone()[0]
        # In-memory test DB uses 'memory' journal mode; file-backed DB uses 'wal'.
        self.assertIn(mode, {"wal", "memory"})
        self.assertEqual(timeout, 5000)
        self.assertEqual(fk, 1)

    def test_health_endpoint(self):
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["phase"], 1)
        self.assertIn("ffmpeg", data["media_tools"])
        self.assertIn("ffprobe", data["media_tools"])
        self.assertEqual(len(data["llm_providers"]), 4)
        self.assertEqual(len(data["tts_providers"]), 5)

    def test_project_crud_lifecycle(self):
        with override_settings(STUDIO_STORAGE_DIR=Path(self.temp_storage.name)):
            create_resp = self.client.post(
                "/api/projects/",
                {
                    "title": "How HTTP/3 Works",
                    "description": "Deep dive into QUIC and multiplexing.",
                    "language": "hinglish",
                    "target_duration_seconds": 420,
                    "audience": "Backend engineers",
                    "technical_depth": "intermediate",
                    "theme_id": "minimal_technical",
                    "tts_provider_id": "indic_speak",
                    "speaker_id": "",
                    "additional_instructions": "Keep diagrams crisp.",
                },
                format="json",
            )
            self.assertEqual(create_resp.status_code, 201)
            project_id = create_resp.json()["id"]
            self.assertTrue((Path(self.temp_storage.name) / project_id).exists())

            list_resp = self.client.get("/api/projects/?q=HTTP")
            self.assertEqual(list_resp.status_code, 200)
            self.assertEqual(len(list_resp.json()), 1)

            patch_resp = self.client.patch(
                f"/api/projects/{project_id}/",
                {"title": "HTTP/3 and QUIC Explained", "current_stage": "storyboard"},
                format="json",
            )
            self.assertEqual(patch_resp.status_code, 200)
            self.assertEqual(patch_resp.json()["title"], "HTTP/3 and QUIC Explained")
            self.assertEqual(patch_resp.json()["current_stage"], "storyboard")

            jobs_resp = self.client.get(f"/api/projects/{project_id}/jobs/")
            self.assertEqual(jobs_resp.status_code, 200)
            self.assertEqual(jobs_resp.json(), [])

            delete_resp = self.client.delete(f"/api/projects/{project_id}/")
            self.assertEqual(delete_resp.status_code, 204)
            self.assertFalse(Project.objects.filter(pk=project_id).exists())
            self.assertFalse((Path(self.temp_storage.name) / project_id).exists())

    def test_project_validation_rejects_bad_inputs(self):
        resp = self.client.post(
            "/api/projects/",
            {"title": "   ", "theme_id": "invalid_theme", "tts_provider_id": "nope"},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        details = resp.json()["error"]["details"]
        self.assertIn("title", details)
        self.assertIn("theme_id", details)
        self.assertIn("tts_provider_id", details)

    def test_settings_rejects_secret_storage_and_masks_keys(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test-secret-value"}):
            get_resp = self.client.get("/api/settings/")
            self.assertEqual(get_resp.status_code, 200)
            raw_text = get_resp.content.decode()
            self.assertNotIn("sk-test-secret-value", raw_text)
            openai_cfg = next(
                p for p in get_resp.json()["providers"] if p["provider_id"] == "openai"
            )
            self.assertTrue(openai_cfg["api_key_configured"])

        bad_patch = self.client.patch(
            "/api/settings/",
            {
                "providers": [
                    {
                        "category": "llm",
                        "provider_id": "openai",
                        "settings": {"api_key": "should-fail"},
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(bad_patch.status_code, 400)

        good_patch = self.client.patch(
            "/api/settings/",
            {
                "providers": [
                    {
                        "category": "llm",
                        "provider_id": "openai",
                        "is_active": True,
                        "model_name": "gpt-4o-mini",
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(good_patch.status_code, 200)
        self.assertFalse(
            ProviderConfiguration.objects.get(category="llm", provider_id="ollama").is_active
        )
        self.assertTrue(
            ProviderConfiguration.objects.get(category="llm", provider_id="openai").is_active
        )

    def test_templates_and_themes_endpoints(self):
        t_resp = self.client.get("/api/templates/")
        self.assertEqual(t_resp.status_code, 200)
        templates = t_resp.json()["templates"]
        self.assertEqual(len(templates), 12)
        self.assertEqual(templates[0]["on_screen_language"], "en")

        detail_resp = self.client.get("/api/templates/flow_diagram/")
        self.assertEqual(detail_resp.status_code, 200)
        self.assertEqual(detail_resp.json()["id"], "flow_diagram")

        missing_resp = self.client.get("/api/templates/nonexistent/")
        self.assertEqual(missing_resp.status_code, 404)

        themes_resp = self.client.get("/api/themes/")
        self.assertEqual(themes_resp.status_code, 200)
        self.assertEqual(len(themes_resp.json()["themes"]), 3)

        t3d_resp = self.client.get("/api/templates/?engine=3d")
        self.assertEqual(t3d_resp.status_code, 200)
        self.assertEqual(len(t3d_resp.json()["templates"]), 12)

        th3d_resp = self.client.get("/api/themes/?engine=3d")
        self.assertEqual(th3d_resp.status_code, 200)
        self.assertEqual(len(th3d_resp.json()["themes"]), 3)

    def test_path_traversal_protection(self):
        with override_settings(STUDIO_STORAGE_DIR=Path(self.temp_storage.name)):
            safe = resolve_storage_path("audio", "scene1.wav", project_id="proj-1")
            self.assertTrue(str(safe).startswith(str(Path(self.temp_storage.name).resolve())))

            with self.assertRaises(PathTraversalError):
                resolve_storage_path("..", "..", "etc", "passwd", project_id="proj-1")
            with self.assertRaises(PathTraversalError):
                resolve_storage_path("audio.wav", project_id="../escape")

    def test_tts_boundary_never_fakes_audio(self):
        registry = build_default_tts_registry()
        for provider_id in ["indic_speak", "http_tts", "kokoro_http", "cli_tts"]:
            provider = registry.get(provider_id)
            status_obj = provider.get_status()
            self.assertFalse(status_obj.available)
            with self.assertRaises(TTSUnavailableError):
                provider.synthesize(
                    SynthesisRequest(
                        text="Hello world",
                        output_path=Path(self.temp_storage.name) / f"{provider_id}.wav",
                        language="hinglish",
                    )
                )

    def test_atomic_job_claiming(self):
        project = Project.objects.create(title="Queue Test")
        job1 = GenerationJob.objects.create(
            project=project, job_type=GenerationJob.JobType.SCRIPT_GENERATION
        )
        claimed1 = claim_next_pending_job()
        self.assertIsNotNone(claimed1)
        self.assertEqual(claimed1.id, job1.id)
        self.assertEqual(claimed1.status, GenerationJob.Status.RUNNING)
        self.assertEqual(claimed1.attempt_count, 1)

        claimed2 = claim_next_pending_job()
        self.assertIsNone(claimed2)
