import json
import os
from unittest.mock import MagicMock, patch
from django.test import TestCase
from rest_framework.test import APIClient
from apps.jobs.models import GenerationJob
from apps.projects.models import Project
from apps.providers.management.commands.seed_defaults import Command as SeedCommand
from apps.providers.models import ProviderConfiguration
from apps.scripts.models import ScriptSection
from apps.storyboards.models import StoryboardScene
from apps.storyboards.services import execute_storyboard_generation_job
from core.manim_engine.schemas import validate_template_params


class Phase3StoryboardTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        SeedCommand().handle()
        self.project = Project.objects.create(
            title="How Kafka Partitions Scale",
            description="Topics, consumer groups, and offset tracking.",
            language="hinglish",
            target_duration_seconds=240,
        )
        ScriptSection.objects.create(
            project=self.project,
            title="Why Partitions Matter",
            content="Ek topic ko multiple partitions mein split karke Kafka parallel consumption allow karta hai.",
            estimated_duration_seconds=60,
            key_concepts=["partitions", "parallelism"],
            position=0,
        )
        ProviderConfiguration.objects.filter(category="llm").update(is_active=False)
        self.gemini_cfg = ProviderConfiguration.objects.get(
            category="llm", provider_id="gemini"
        )
        self.gemini_cfg.is_active = True
        self.gemini_cfg.model_name = "test-gemini-model"
        self.gemini_cfg.save()

    def test_template_param_validation_rules(self):
        # Unknown template rejected
        with self.assertRaises(ValueError):
            validate_template_params("made_up_template", {"title": "Hi"})

        # Devanagari rejected in on-screen visual config
        with self.assertRaises(ValueError):
            validate_template_params(
                "title_animation",
                {"title": "नमस्ते दुनिया", "subtitle": "Test", "eyebrow": ""},
            )

        # Invalid architecture_diagram connection reference rejected
        with self.assertRaises(ValueError):
            validate_template_params(
                "architecture_diagram",
                {
                    "title": "Bad Graph",
                    "components": [
                        {"id": "producer", "label": "Producer"},
                        {"id": "broker", "label": "Broker"},
                    ],
                    "connections": [
                        {"from_id": "producer", "to_id": "missing_node", "label": "send"},
                    ],
                },
            )

        # Invalid code highlight range rejected
        with self.assertRaises(ValueError):
            validate_template_params(
                "code_walkthrough",
                {
                    "title": "Consumer",
                    "language": "python",
                    "code": "for msg in consumer:\n    print(msg)",
                    "highlights": [{"line_start": 3, "line_end": 1, "label": "bad"}],
                },
            )

    def test_storyboard_generation_crud_reorder_duplicate_and_approve(self):
        valid_storyboard = {
            "scenes": [
                {
                    "title": "Kafka Partitions Intro",
                    "narration": "Aaj hum samjhenge ki Kafka partitions throughput kaise scale karte hain.",
                    "visual_objective": "Show title card with lesson context.",
                    "template_id": "title_animation",
                    "visual_config": {
                        "title": "Kafka Partitions",
                        "subtitle": "Scaling event streams horizontally",
                        "eyebrow": "DISTRIBUTED SYSTEMS",
                    },
                    "estimated_duration_seconds": 15,
                    "transition": {"type": "fade", "duration_seconds": 0.4},
                },
                {
                    "title": "Producer To Broker Flow",
                    "narration": "Producer messages ko partition key ke basis pe alag brokers par bhejta hai.",
                    "visual_objective": "Diagram message routing from producer through topic partitions.",
                    "template_id": "architecture_diagram",
                    "visual_config": {
                        "title": "Partition Routing",
                        "components": [
                            {"id": "prod", "label": "Producer", "layer": "edge"},
                            {"id": "part0", "label": "Partition 0", "layer": "broker"},
                            {"id": "part1", "label": "Partition 1", "layer": "broker"},
                        ],
                        "connections": [
                            {"from_id": "prod", "to_id": "part0", "label": "key A"},
                            {"from_id": "prod", "to_id": "part1", "label": "key B"},
                        ],
                    },
                    "estimated_duration_seconds": 30,
                    "transition": {"type": "slide", "duration_seconds": 0.5},
                },
            ]
        }

        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}):
            gen_resp = self.client.post(
                f"/api/projects/{self.project.id}/generate-storyboard/",
                {},
                format="json",
            )
            self.assertEqual(gen_resp.status_code, 202)
            job = GenerationJob.objects.get(pk=gen_resp.json()["id"])

            mock_provider = MagicMock()
            mock_provider.generate.return_value = MagicMock(
                text=json.dumps(valid_storyboard), usage=None
            )
            with patch("core.ai.service.get_llm_provider", return_value=mock_provider):
                execute_storyboard_generation_job(job)

            job.refresh_from_db()
            self.assertEqual(job.status, GenerationJob.Status.COMPLETED)

            sb_resp = self.client.get(f"/api/projects/{self.project.id}/storyboard/")
            self.assertEqual(sb_resp.status_code, 200)
            scenes = sb_resp.json()["scenes"]
            self.assertEqual(len(scenes), 2)
            id_a, id_b = scenes[0]["id"], scenes[1]["id"]

            # Overwrite guard returns 409 without confirmation
            blocked = self.client.post(
                f"/api/projects/{self.project.id}/generate-storyboard/",
                {},
                format="json",
            )
            self.assertEqual(blocked.status_code, 409)

            # Reorder preserves stable UUIDs
            reorder_resp = self.client.patch(
                f"/api/projects/{self.project.id}/storyboard/",
                {"scene_ids": [id_b, id_a]},
                format="json",
            )
            self.assertEqual(reorder_resp.status_code, 200)
            self.assertEqual(reorder_resp.json()["scenes"][0]["id"], id_b)
            self.assertEqual(reorder_resp.json()["scenes"][1]["id"], id_a)

            # Duplicate inserts clone directly after source with new UUID
            dup_resp = self.client.post(f"/api/scenes/{id_b}/duplicate/")
            self.assertEqual(dup_resp.status_code, 201)
            clone_id = dup_resp.json()["id"]
            self.assertNotEqual(clone_id, id_b)
            self.assertEqual(dup_resp.json()["position"], 1)

            # Switching template without visual_config loads safe defaults
            switch_resp = self.client.patch(
                f"/api/scenes/{clone_id}/",
                {"template_id": "step_by_step"},
                format="json",
            )
            self.assertEqual(switch_resp.status_code, 200)
            self.assertIn("steps", switch_resp.json()["visual_config"])

            # Reject Devanagari in scene title while allowing Hindi in narration
            bad_title = self.client.patch(
                f"/api/scenes/{clone_id}/",
                {"title": "गलत शीर्षक"},
                format="json",
            )
            self.assertEqual(bad_title.status_code, 400)

            hindi_narration = self.client.patch(
                f"/api/scenes/{clone_id}/",
                {"narration": "यहाँ हम Kafka consumer groups के बारे में सीखेंगे।"},
                format="json",
            )
            self.assertEqual(hindi_narration.status_code, 200)

            # Delete scene re-indexes remaining positions cleanly
            del_resp = self.client.delete(f"/api/scenes/{clone_id}/")
            self.assertEqual(del_resp.status_code, 204)
            positions = list(
                self.project.storyboard_scenes.order_by("position").values_list(
                    "position", flat=True
                )
            )
            self.assertEqual(positions, [0, 1])

            # Approve storyboard moves to preview stage
            approve = self.client.post(
                f"/api/projects/{self.project.id}/approve-storyboard/"
            )
            self.assertEqual(approve.status_code, 200)
            self.project.refresh_from_db()
            self.assertEqual(self.project.status, Project.Status.STORYBOARD_READY)
            self.assertEqual(self.project.current_stage, Project.Stage.PREVIEW)

    def test_manual_storyboard_prompt_and_dirty_json_import(self):
        prompt_resp = self.client.post(
            f"/api/projects/{self.project.id}/storyboard/manual-prompt/",
            {"instructions": "Keep each visual beat concise."},
            format="json",
        )
        self.assertEqual(prompt_resp.status_code, 200)
        combined = prompt_resp.json()["combined_prompt"]
        self.assertIn("REGISTERED TEMPLATE LIBRARY", combined)
        self.assertIn("architecture_diagram", combined)
        self.assertIn("Why Partitions Matter", combined)

        dirty_json = (
            "```json\n"
            "{\\\n"
            '  &#x20;"scenes": [\n'
            "    {\n"
            '      "title": "Message Flow",\n'
            '      "narration": "Request pehle gateway se hoti hui worker tak jati hai.",\n'
            '      "visual_objective": "Show horizontal 2-step flow diagram.",\n'
            '      "template_id": "flow_diagram",\n'
            '      "visual_config": {\n'
            '        "title": "Pipeline",\n'
            '        "direction": "horizontal",\n'
            '        "nodes": \\[\n'
            '          {"id": "n1", "label": "Producer", "description": "Emit event"},\n'
            '          {"id": "n2", "label": "Broker", "description": "Store log"}\n'
            "        \\]\n"
            "      },\n"
            '      "estimated_duration_seconds": 20\n'
            "    }\n"
            "  ]\n"
            "}\n"
            "```"
        )
        imp_resp = self.client.post(
            f"/api/projects/{self.project.id}/storyboard/manual-import/",
            {"raw_response": dirty_json},
            format="json",
        )
        self.assertEqual(imp_resp.status_code, 200, imp_resp.content.decode())
        self.assertEqual(imp_resp.json()["scene_count"], 1)
        scene = imp_resp.json()["scenes"][0]
        self.assertEqual(scene["template_id"], "flow_diagram")

        # Manual import rejects unknown template ID clearly
        bad_tpl = self.client.post(
            f"/api/projects/{self.project.id}/storyboard/manual-import/",
            {
                "confirm_overwrite": True,
                "raw_response": json.dumps(
                    {
                        "scenes": [
                            {
                                "title": "Bad",
                                "narration": "Some narration text here for validation.",
                                "visual_objective": "Show something.",
                                "template_id": "invalid_tpl",
                                "visual_config": {},
                                "estimated_duration_seconds": 10,
                            }
                        ]
                    }
                ),
            },
            format="json",
        )
        self.assertEqual(bad_tpl.status_code, 400)
        self.assertIn("Unknown template_id", bad_tpl.json()["error"]["message"])

    def test_new_template_defaults_and_validations(self):
        from core.manim_engine.registry import TEMPLATE_SPECS
        from core.manim_engine.templates import TEMPLATE_REGISTRY

        self.assertEqual(len(TEMPLATE_SPECS), 12)
        for tid, spec in TEMPLATE_SPECS.items():
            self.assertTrue(spec.implemented, f"{tid} should be implemented")
            self.assertIn(tid, TEMPLATE_REGISTRY)
            validated = validate_template_params(tid, spec.defaults)
            self.assertIsInstance(validated, dict)

        # math_graph rejects invalid ranges and Devanagari
        with self.assertRaises(ValueError):
            validate_template_params(
                "math_graph",
                {
                    "title": "Bad Range",
                    "x_min": 5,
                    "x_max": 2,
                    "curves": [{"label": "f", "expression": "x**2"}],
                },
            )
        with self.assertRaises(ValueError):
            validate_template_params(
                "math_graph",
                {
                    "title": "ग्राफ",
                    "curves": [{"label": "f", "expression": "x**2"}],
                },
            )

        # packet_animation rejects unknown endpoints and duplicate endpoint IDs
        with self.assertRaises(ValueError):
            validate_template_params(
                "packet_animation",
                {
                    "title": "Bad Packet",
                    "endpoints": [
                        {"id": "a", "label": "Client"},
                        {"id": "b", "label": "Server"},
                    ],
                    "packets": [
                        {"from_id": "a", "to_id": "ghost", "label": "SYN"},
                    ],
                },
            )
        with self.assertRaises(ValueError):
            validate_template_params(
                "packet_animation",
                {
                    "title": "Duplicate Endpoint",
                    "endpoints": [
                        {"id": "a", "label": "Client"},
                        {"id": "a", "label": "Server"},
                    ],
                    "packets": [
                        {"from_id": "a", "to_id": "a", "label": "SYN"},
                    ],
                },
            )

        # comparison_scene rejects empty/whitespace-only column points
        with self.assertRaises(ValueError):
            validate_template_params(
                "comparison_scene",
                {
                    "title": "Empty Points",
                    "left": {"heading": "A", "points": ["   "]},
                    "right": {"heading": "B", "points": ["Valid"]},
                },
            )

        # timeline_scene requires at least 2 events
        with self.assertRaises(ValueError):
            validate_template_params(
                "timeline_scene",
                {
                    "title": "Too Short",
                    "events": [{"date": "2020", "label": "Only one"}],
                },
            )

    def test_three_d_voxel_template_defaults_and_validations(self):
        from core.three_engine.registry import THREE_TEMPLATE_SPECS
        from core.three_engine.runner import probe_three_renderer

        self.assertEqual(len(THREE_TEMPLATE_SPECS), 12)
        for tid, spec in THREE_TEMPLATE_SPECS.items():
            self.assertTrue(spec.implemented)
            self.assertEqual(spec.engine, "3d")
            validated = validate_template_params(tid, spec.defaults)
            self.assertIsInstance(validated, dict)

        with self.assertRaises(ValueError):
            validate_template_params(
                "voxel_bot_swarm",
                {"title": "बॉट हमला"},
            )

        with self.assertRaises(ValueError):
            validate_template_params(
                "voxel_server_rack",
                {
                    "title": "Bad Link",
                    "nodes": [
                        {"id": "a", "label": "Edge"},
                        {"id": "b", "label": "API"},
                    ],
                    "links": [{"from_id": "a", "to_id": "missing"}],
                },
            )

        # Ensure probe returns structured health object without throwing
        status = probe_three_renderer()
        self.assertEqual(status["name"], "three_voxel")
        self.assertIn("bundle_ready", status)
