import shutil
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from apps.jobs.models import GenerationJob
from apps.projects.models import Project
from apps.providers.management.commands.seed_defaults import Command as SeedCommand
from apps.providers.models import ProviderConfiguration
from apps.rendering.audio_services import execute_audio_generation_job
from apps.rendering.export_services import execute_final_export_job
from apps.rendering.services import execute_scene_preview_job
from apps.storyboards.models import StoryboardScene
from core.media.video import concat_scene_segments, normalize_and_mux_scene
from core.tts import build_default_tts_registry


class Phase4RenderingTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.project = Project.objects.create(
            title="Manim Preview Test",
            theme_id="minimal_technical",
        )
        self.scene = StoryboardScene.objects.create(
            project=self.project,
            title="Intro Card",
            narration="Welcome to the lesson.",
            visual_objective="Display lesson title.",
            template_id="title_animation",
            visual_config={"title": "Intro", "subtitle": "Sub", "eyebrow": "CH 1"},
            estimated_duration_seconds=4.0,
        )

    def test_preview_queue_duplicate_guard_and_range_streaming(self):
        with override_settings(STUDIO_STORAGE_DIR=Path(self.temp_dir.name)):
            resp = self.client.post(f"/api/scenes/{self.scene.id}/preview/")
            self.assertEqual(resp.status_code, 202)
            job = GenerationJob.objects.get(pk=resp.json()["id"])

            # Duplicate active preview for same scene returns 409
            dup = self.client.post(f"/api/scenes/{self.scene.id}/preview/")
            self.assertEqual(dup.status_code, 409)

            # Fake subprocess writes dummy MP4 bytes so unit test stays fast
            def fake_render(**kwargs):
                out: Path = kwargs["output_path"]
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(b"0123456789ABCDEF" * 16)
                return out

            with patch("apps.rendering.services.render_scene_subprocess", side_effect=fake_render):
                execute_scene_preview_job(job)

            job.refresh_from_db()
            self.scene.refresh_from_db()
            self.assertEqual(job.status, GenerationJob.Status.COMPLETED)
            self.assertEqual(self.scene.video_status, StoryboardScene.AssetStatus.READY)
            self.assertTrue(self.scene.preview_video_path.endswith(".mp4"))

            # Full GET
            media_resp = self.client.get(f"/api/scenes/{self.scene.id}/media/preview/")
            self.assertEqual(media_resp.status_code, 200)
            self.assertEqual(media_resp["Accept-Ranges"], "bytes")

            # Partial Range GET (206)
            range_resp = self.client.get(
                f"/api/scenes/{self.scene.id}/media/preview/",
                HTTP_RANGE="bytes=0-15",
            )
            self.assertEqual(range_resp.status_code, 206)
            self.assertEqual(range_resp["Content-Range"], "bytes 0-15/256")
            self.assertEqual(b"".join(range_resp.streaming_content), b"0123456789ABCDEF")

            # Path traversal guard blocks tampered relative path
            self.scene.preview_video_path = "../../etc/passwd"
            self.scene.save(update_fields=["preview_video_path"])
            blocked = self.client.get(f"/api/scenes/{self.scene.id}/media/preview/")
            self.assertEqual(blocked.status_code, 403)

    def test_audio_generation_honest_unavailability_and_macos_say_speakers(self):
        SeedCommand().handle()
        # Indic-Speak is unconfigured: generate-audio fails fast with 400 (never fakes audio)
        self.project.tts_provider_id = "indic_speak"
        self.project.save(update_fields=["tts_provider_id"])
        unavail = self.client.post(f"/api/scenes/{self.scene.id}/generate-audio/")
        self.assertEqual(unavail.status_code, 400)

        # Speakers endpoint lists macOS say voices on macOS
        speakers_resp = self.client.get("/api/tts/providers/macos_say/speakers/")
        self.assertEqual(speakers_resp.status_code, 200)
        self.assertIsInstance(speakers_resp.json()["speakers"], list)

    def test_kokoro_http_adapter_request_contract(self):
        SeedCommand().handle()
        cfg = ProviderConfiguration.objects.get(category="tts", provider_id="kokoro_http")
        cfg.endpoint_url = "http://127.0.0.1:8880"
        cfg.model_name = "kokoro"
        cfg.default_speaker = "af_heart"
        cfg.save()

        registry = build_default_tts_registry()
        kokoro = registry.get("kokoro_http")
        self.assertTrue(kokoro.get_status().available)

        # Execute audio job with mocked Kokoro synthesize writing canonical dummy bytes
        self.project.tts_provider_id = "kokoro_http"
        self.project.save(update_fields=["tts_provider_id"])
        with override_settings(STUDIO_STORAGE_DIR=Path(self.temp_dir.name)):
            resp = self.client.post(f"/api/scenes/{self.scene.id}/generate-audio/")
            self.assertEqual(resp.status_code, 202)
            job = GenerationJob.objects.get(pk=resp.json()["id"])

            from core.tts.base import SynthesisResult

            def fake_synth(req):
                req.output_path.parent.mkdir(parents=True, exist_ok=True)
                req.output_path.write_bytes(b"RIFF" + b"\x00" * 64)
                return SynthesisResult(
                    output_path=req.output_path,
                    duration_seconds=3.25,
                    sample_rate=24000,
                    provider_id="kokoro_http",
                    speaker_id=req.speaker_id,
                )

            with patch.object(kokoro, "synthesize", side_effect=fake_synth):
                with patch("apps.rendering.audio_services.build_default_tts_registry", return_value=registry):
                    execute_audio_generation_job(job)

            job.refresh_from_db()
            self.scene.refresh_from_db()
            self.assertEqual(job.status, GenerationJob.Status.COMPLETED)
            self.assertEqual(self.scene.audio_status, StoryboardScene.AssetStatus.READY)
            self.assertEqual(self.scene.actual_audio_duration_seconds, 3.25)

            audio_resp = self.client.get(f"/api/scenes/{self.scene.id}/audio/")
            self.assertEqual(audio_resp.status_code, 200)

    def test_ffmpeg_reencodes_mismatched_clip_pads_to_audio_and_concats(self):
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            self.skipTest("ffmpeg not installed")

        root = Path(self.temp_dir.name)
        raw_video = root / "raw_320x240.mp4"
        wav_audio = root / "narration_2s.wav"
        seg1 = root / "seg1.mp4"
        seg2 = root / "seg2.mp4"
        final_mp4 = root / "final.mp4"

        # Generate a 1.2s 320x240@15fps video (deliberately wrong size/fps/duration)
        subprocess.run(
            [
                ffmpeg, "-y", "-v", "error",
                "-f", "lavfi", "-i", "color=c=#101216:s=320x240:r=15:d=1.2",
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                str(raw_video),
            ],
            check=True,
        )
        # Generate a 2.0s 24kHz mono WAV tone
        subprocess.run(
            [
                ffmpeg, "-y", "-v", "error",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=24000:duration=2.0",
                "-c:a", "pcm_s16le",
                str(wav_audio),
            ],
            check=True,
        )

        # Normalize & mux to 640x360@30fps with 0.3s tail padding -> target ~2.30s
        info1 = normalize_and_mux_scene(
            video_path=raw_video,
            audio_path=wav_audio,
            output_path=seg1,
            width=640,
            height=360,
            fps=30,
            padding_seconds=0.3,
        )
        self.assertEqual(info1.width, 640)
        self.assertEqual(info1.height, 360)
        self.assertAlmostEqual(info1.fps, 30.0, delta=0.1)
        self.assertEqual(info1.codec_name, "h264")
        self.assertEqual(info1.pix_fmt, "yuv420p")
        self.assertTrue(info1.has_audio)
        self.assertAlmostEqual(info1.duration_seconds, 2.3, delta=0.15)

        shutil.copy(seg1, seg2)
        final_info = concat_scene_segments(
            segment_paths=[seg1, seg2],
            output_path=final_mp4,
            width=640,
            height=360,
            fps=30,
        )
        self.assertEqual(final_info.width, 640)
        self.assertEqual(final_info.height, 360)
        self.assertTrue(final_info.has_audio)
        self.assertAlmostEqual(final_info.duration_seconds, 4.6, delta=0.25)

    def test_final_export_api_and_download_flow(self):
        SeedCommand().handle()
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            self.skipTest("ffmpeg not installed")

        with override_settings(STUDIO_STORAGE_DIR=Path(self.temp_dir.name)):
            audio_dir = Path(self.temp_dir.name) / str(self.project.id) / "audio"
            audio_dir.mkdir(parents=True, exist_ok=True)
            wav_file = audio_dir / "scene.wav"
            subprocess.run(
                [
                    ffmpeg, "-y", "-v", "error",
                    "-f", "lavfi", "-i", "sine=frequency=520:sample_rate=24000:duration=1.0",
                    "-c:a", "pcm_s16le",
                    str(wav_file),
                ],
                check=True,
            )
            self.scene.audio_file_path = f"{self.project.id}/audio/scene.wav"
            self.scene.actual_audio_duration_seconds = 1.0
            self.scene.audio_status = StoryboardScene.AssetStatus.READY
            self.scene.save()

            render_resp = self.client.post(
                f"/api/projects/{self.project.id}/render/",
                {"quality": "draft", "padding_seconds": 0.2},
                format="json",
            )
            self.assertEqual(render_resp.status_code, 202)
            job = GenerationJob.objects.get(pk=render_resp.json()["id"])

            # Duplicate active export blocked with 409
            dup = self.client.post(
                f"/api/projects/{self.project.id}/render/",
                {"quality": "draft"},
                format="json",
            )
            self.assertEqual(dup.status_code, 409)

            def fake_manim_render(**kwargs):
                out: Path = kwargs["output_path"]
                out.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(
                    [
                        ffmpeg, "-y", "-v", "error",
                        "-f", "lavfi", "-i", "color=c=#121214:s=640x360:r=15:d=0.8",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        str(out),
                    ],
                    check=True,
                )
                return out

            with patch("apps.rendering.export_services.render_scene_subprocess", side_effect=fake_manim_render):
                execute_final_export_job(job)

            job.refresh_from_db()
            self.project.refresh_from_db()
            self.assertEqual(job.status, GenerationJob.Status.COMPLETED)
            self.assertEqual(self.project.status, Project.Status.COMPLETED)

            exp_resp = self.client.get(f"/api/projects/{self.project.id}/export/")
            self.assertEqual(exp_resp.status_code, 200)
            self.assertTrue(exp_resp.json()["available"])
            self.assertEqual(exp_resp.json()["metadata"]["width"], 1280)
            self.assertEqual(exp_resp.json()["metadata"]["height"], 720)

            dl_resp = self.client.get(f"/api/projects/{self.project.id}/export/media/?download=1")
            self.assertEqual(dl_resp.status_code, 200)
            self.assertIn("attachment; filename=", dl_resp["Content-Disposition"])

    def test_tts_playground_endpoint(self):
        SeedCommand().handle()
        # Empty text rejected
        bad = self.client.post(
            "/api/tts/playground/",
            {"provider_id": "macos_say", "text": "   "},
            format="json",
        )
        self.assertEqual(bad.status_code, 400)

        # Unconfigured provider returns 400 honestly
        unavail = self.client.post(
            "/api/tts/playground/",
            {"provider_id": "cli_tts", "text": "Testing"},
            format="json",
        )
        self.assertEqual(unavail.status_code, 400)

        # Mocked synthesis returns WAV bytes with timing/duration headers
        from core.tts.base import SynthesisResult

        registry = build_default_tts_registry()
        say_provider = registry.get("macos_say")

        def fake_synth(req):
            req.output_path.write_bytes(b"RIFF" + b"\x00" * 100)
            return SynthesisResult(
                output_path=req.output_path,
                duration_seconds=2.5,
                sample_rate=24000,
                provider_id="macos_say",
                speaker_id=req.speaker_id,
            )

        with patch.object(say_provider, "synthesize", side_effect=fake_synth):
            with patch(
                "apps.rendering.views.build_default_tts_registry", return_value=registry
            ):
                ok = self.client.post(
                    "/api/tts/playground/",
                    {"provider_id": "macos_say", "speaker_id": "Daniel", "text": "Hello!"},
                    format="json",
                )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok["Content-Type"], "audio/wav")
        self.assertEqual(ok["X-Audio-Duration-Seconds"], "2.500")
        self.assertEqual(ok["X-Sample-Rate"], "24000")
        self.assertEqual(ok["X-Speaker-Id"], "Daniel")

    def test_template_playground_preview_endpoint(self):
        # Unknown template -> 404
        missing = self.client.post("/api/templates/nope/preview/", {}, format="json")
        self.assertEqual(missing.status_code, 404)

        # Devanagari rejected -> 400
        bad = self.client.post(
            "/api/templates/title_animation/preview/",
            {"visual_config": {"title": "नमस्ते", "subtitle": "", "eyebrow": ""}},
            format="json",
        )
        self.assertEqual(bad.status_code, 400)

        def fake_render(**kwargs):
            out: Path = kwargs["output_path"]
            out.write_bytes(b"ftypmp42" + b"\x00" * 64)
            return out

        with patch("apps.rendering.views.render_scene_subprocess", side_effect=fake_render):
            ok = self.client.post(
                "/api/templates/title_animation/preview/",
                {"theme_id": "minimal_technical", "duration_seconds": 4},
                format="json",
            )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok["Content-Type"], "video/mp4")
        self.assertIn("X-Render-Elapsed-Seconds", ok)
