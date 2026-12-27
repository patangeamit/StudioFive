from __future__ import annotations

import mimetypes
import re
import tempfile
import time
from pathlib import Path
from django.http import FileResponse, HttpResponse, StreamingHttpResponse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.jobs.models import GenerationJob
from apps.jobs.serializers import GenerationJobSerializer
from apps.projects.models import Project
from apps.storyboards.models import StoryboardScene
from core.manim_engine.registry import get_template, list_templates
from core.manim_engine.runner import render_scene_subprocess
from core.manim_engine.schemas import validate_template_params
from core.manim_engine.themes.registry import THEME_REGISTRY, list_themes
from core.paths import PathTraversalError, resolve_storage_path
from core.three_engine.registry import get_three_template, list_three_templates
from core.three_engine.runner import render_three_scene_subprocess
from core.three_engine.themes import THREE_THEME_REGISTRY, list_three_themes
from core.tts import SynthesisRequest, TTSUnavailableError, build_default_tts_registry
from .audio_services import resolve_tts_selection

_RANGE_RE = re.compile(r"bytes=(\d+)-(\d*)")


def _stream_file_with_range(request, file_path: Path, content_type: str):
    file_size = file_path.stat().st_size
    range_header = request.META.get("HTTP_RANGE", "").strip()
    match = _RANGE_RE.match(range_header) if range_header else None

    if not match:
        resp = FileResponse(open(file_path, "rb"), content_type=content_type)
        resp["Content-Length"] = str(file_size)
        resp["Accept-Ranges"] = "bytes"
        resp["Cache-Control"] = "no-store"
        return resp

    first_byte = int(match.group(1))
    last_byte = int(match.group(2)) if match.group(2) else file_size - 1
    if first_byte >= file_size:
        resp = HttpResponse(status=416)
        resp["Content-Range"] = f"bytes */{file_size}"
        return resp
    last_byte = min(last_byte, file_size - 1)
    length = last_byte - first_byte + 1

    def _iter_range(path: Path, start: int, count: int, chunk_size: int = 65536):
        with open(path, "rb") as fh:
            fh.seek(start)
            remaining = count
            while remaining > 0:
                chunk = fh.read(min(chunk_size, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    resp = StreamingHttpResponse(
        _iter_range(file_path, first_byte, length),
        status=206,
        content_type=content_type,
    )
    resp["Content-Length"] = str(length)
    resp["Content-Range"] = f"bytes {first_byte}-{last_byte}/{file_size}"
    resp["Accept-Ranges"] = "bytes"
    resp["Cache-Control"] = "no-store"
    return resp


class TemplateListView(APIView):
    def get(self, request):
        engine = (request.query_params.get("engine") or "").strip().lower()
        if engine == "3d":
            return Response({"templates": list_three_templates()})
        if engine == "all":
            return Response({"templates": list_templates() + list_three_templates()})
        return Response({"templates": list_templates()})


class TemplateDetailView(APIView):
    def get(self, request, template_id: str):
        template = get_template(template_id) or get_three_template(template_id)
        if template is None:
            return Response(
                {"error": {"status": 404, "message": f"Unknown template '{template_id}'."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(template)


class ThemeListView(APIView):
    def get(self, request):
        engine = (request.query_params.get("engine") or "").strip().lower()
        if engine == "3d":
            return Response({"themes": list_three_themes()})
        if engine == "all":
            return Response({"themes": list_themes() + list_three_themes()})
        return Response({"themes": list_themes()})


class TemplatePlaygroundPreviewView(APIView):
    """Render a standalone preview clip directly for any registered 2D or 3D template."""

    def post(self, request, template_id: str):
        template = get_template(template_id)
        is_3d = False
        if template is None:
            template = get_three_template(template_id)
            is_3d = template is not None
        if template is None:
            return Response(
                {"error": {"status": 404, "message": f"Unknown template '{template_id}'."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        default_theme = "cyber_explainer_dark" if is_3d else "three_blue_one_brown_dark"
        theme_id = str(request.data.get("theme_id") or default_theme).strip()
        allowed_themes = THREE_THEME_REGISTRY if is_3d else THEME_REGISTRY
        if theme_id not in allowed_themes:
            return Response(
                {
                    "error": {
                        "status": 400,
                        "message": f"Unknown theme '{theme_id}'. Choose one of: {', '.join(allowed_themes.keys())}.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        raw_config = request.data.get("visual_config")
        if raw_config is None:
            raw_config = dict(template["defaults"])

        try:
            visual_config = validate_template_params(template_id, raw_config)
        except ValueError as exc:
            return Response(
                {"error": {"status": 400, "message": str(exc)}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            duration = max(3.0, min(30.0, float(request.data.get("duration_seconds", 6.0))))
        except (TypeError, ValueError):
            duration = 6.0

        aspect = str(request.data.get("aspect") or ("9:16" if is_3d else "16:9"))
        t0 = time.monotonic()
        try:
            with tempfile.TemporaryDirectory(prefix="studio_tpl_preview_") as tmp_dir:
                out_mp4 = Path(tmp_dir) / "preview.mp4"
                if is_3d:
                    w, h = (540, 960) if aspect == "9:16" else (960, 540)
                    render_three_scene_subprocess(
                        template_id=template_id,
                        visual_config=visual_config,
                        theme_id=theme_id,
                        output_path=out_mp4,
                        duration_seconds=duration,
                        width=w,
                        height=h,
                        fps=24,
                        quality="preview",
                        timeout_seconds=180.0,
                    )
                else:
                    render_scene_subprocess(
                        template_id=template_id,
                        visual_config=visual_config,
                        theme_id=theme_id,
                        output_path=out_mp4,
                        duration_seconds=duration,
                        width=854,
                        height=480,
                        fps=15,
                        quality="preview",
                        timeout_seconds=120.0,
                    )
                video_bytes = out_mp4.read_bytes()
        except Exception as exc:
            engine_label = "3D voxel" if is_3d else "Manim"
            return Response(
                {"error": {"status": 502, "message": f"{engine_label} render failed: {exc}"}},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        elapsed = round(time.monotonic() - t0, 2)
        resp = HttpResponse(video_bytes, content_type="video/mp4")
        resp["Content-Length"] = str(len(video_bytes))
        resp["Cache-Control"] = "no-store"
        resp["X-Render-Elapsed-Seconds"] = f"{elapsed:.2f}"
        return resp


class ScenePreviewRenderView(APIView):
    def post(self, request, pk):
        try:
            scene = StoryboardScene.objects.select_related("project").get(pk=pk)
        except StoryboardScene.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Scene not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Prevent two simultaneous rendering jobs against the same scene
        existing = GenerationJob.objects.filter(
            scene=scene,
            job_type__in=[GenerationJob.JobType.SCENE_PREVIEW, GenerationJob.JobType.SCENE_RENDER],
            status__in=[GenerationJob.Status.PENDING, GenerationJob.Status.RUNNING],
        ).first()
        if existing:
            return Response(
                {
                    "error": {
                        "status": 409,
                        "message": "A rendering job is already queued or running for this scene.",
                    }
                },
                status=status.HTTP_409_CONFLICT,
            )

        job = GenerationJob.objects.create(
            project=scene.project,
            scene=scene,
            job_type=GenerationJob.JobType.SCENE_PREVIEW,
            status=GenerationJob.Status.PENDING,
            progress=0,
            payload={"template_id": scene.template_id, "quality": "preview"},
        )
        return Response(GenerationJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)


class ProjectPreviewAllView(APIView):
    def post(self, request, pk):
        try:
            project = Project.objects.get(pk=pk)
        except Project.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        scenes = list(project.storyboard_scenes.all().order_by("position"))
        if not scenes:
            return Response(
                {"error": {"status": 400, "message": "Project has no storyboard scenes to preview."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queued_jobs = []
        skipped_count = 0
        for scene in scenes:
            active = GenerationJob.objects.filter(
                scene=scene,
                job_type__in=[
                    GenerationJob.JobType.SCENE_PREVIEW,
                    GenerationJob.JobType.SCENE_RENDER,
                ],
                status__in=[GenerationJob.Status.PENDING, GenerationJob.Status.RUNNING],
            ).exists()
            if active:
                skipped_count += 1
                continue
            job = GenerationJob.objects.create(
                project=project,
                scene=scene,
                job_type=GenerationJob.JobType.SCENE_PREVIEW,
                status=GenerationJob.Status.PENDING,
                progress=0,
                payload={"template_id": scene.template_id, "quality": "preview"},
            )
            queued_jobs.append(job)

        return Response(
            {
                "queued_count": len(queued_jobs),
                "skipped_count": skipped_count,
                "jobs": GenerationJobSerializer(queued_jobs, many=True).data,
            },
            status=status.HTTP_202_ACCEPTED,
        )


class SceneMediaView(APIView):
    """Safely stream scene preview video, final video, or narration audio with Range support."""

    def get(self, request, pk, kind: str):
        try:
            scene = StoryboardScene.objects.get(pk=pk)
        except StoryboardScene.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Scene not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        field_map = {
            "preview": scene.preview_video_path,
            "video": scene.video_file_path,
            "audio": scene.audio_file_path,
        }
        if kind not in field_map:
            return Response(
                {"error": {"status": 400, "message": f"Unsupported media kind '{kind}'."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        rel_path = field_map[kind]
        if not rel_path:
            return Response(
                {"error": {"status": 404, "message": f"No {kind} file available for this scene."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            file_path = resolve_storage_path(rel_path)
        except PathTraversalError:
            return Response(
                {"error": {"status": 403, "message": "Invalid media path."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        if not file_path.exists() or not file_path.is_file():
            return Response(
                {"error": {"status": 404, "message": "Media file missing on disk."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        content_type = mimetypes.guess_type(str(file_path))[0] or (
            "audio/wav" if kind == "audio" else "video/mp4"
        )
        return _stream_file_with_range(request, file_path, content_type)


class SceneGenerateAudioView(APIView):
    def post(self, request, pk):
        try:
            scene = StoryboardScene.objects.select_related("project").get(pk=pk)
        except StoryboardScene.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Scene not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not scene.narration.strip():
            return Response(
                {"error": {"status": 400, "message": "Scene narration is empty."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        override_provider = request.data.get("provider_id")
        override_speaker = request.data.get("speaker_id")
        provider_id, speaker_id, _ = resolve_tts_selection(
            scene,
            override_provider=override_provider,
            override_speaker=override_speaker,
        )

        registry = build_default_tts_registry()
        try:
            tts_status = registry.get(provider_id).get_status()
        except KeyError:
            return Response(
                {"error": {"status": 400, "message": f"Unknown TTS provider '{provider_id}'."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not tts_status.available:
            return Response(
                {"error": {"status": 400, "message": tts_status.message}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        existing = GenerationJob.objects.filter(
            scene=scene,
            job_type=GenerationJob.JobType.AUDIO_GENERATION,
            status__in=[GenerationJob.Status.PENDING, GenerationJob.Status.RUNNING],
        ).first()
        if existing:
            return Response(
                {
                    "error": {
                        "status": 409,
                        "message": "An audio generation job is already queued or running for this scene.",
                    }
                },
                status=status.HTTP_409_CONFLICT,
            )

        job = GenerationJob.objects.create(
            project=scene.project,
            scene=scene,
            job_type=GenerationJob.JobType.AUDIO_GENERATION,
            status=GenerationJob.Status.PENDING,
            progress=0,
            payload={"provider_id": provider_id, "speaker_id": speaker_id},
        )
        return Response(GenerationJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)


class ProjectGenerateAllAudioView(APIView):
    def post(self, request, pk):
        try:
            project = Project.objects.get(pk=pk)
        except Project.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        scenes = list(project.storyboard_scenes.all().order_by("position"))
        if not scenes:
            return Response(
                {"error": {"status": 400, "message": "Project has no scenes."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        override_provider = request.data.get("provider_id")
        override_speaker = request.data.get("speaker_id")
        provider_id, speaker_id, _ = resolve_tts_selection(
            scenes[0],
            override_provider=override_provider,
            override_speaker=override_speaker,
        )

        registry = build_default_tts_registry()
        try:
            tts_status = registry.get(provider_id).get_status()
        except KeyError:
            return Response(
                {"error": {"status": 400, "message": f"Unknown TTS provider '{provider_id}'."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not tts_status.available:
            return Response(
                {"error": {"status": 400, "message": tts_status.message}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queued = []
        skipped = 0
        for scene in scenes:
            if not scene.narration.strip():
                skipped += 1
                continue
            active = GenerationJob.objects.filter(
                scene=scene,
                job_type=GenerationJob.JobType.AUDIO_GENERATION,
                status__in=[GenerationJob.Status.PENDING, GenerationJob.Status.RUNNING],
            ).exists()
            if active:
                skipped += 1
                continue
            job = GenerationJob.objects.create(
                project=project,
                scene=scene,
                job_type=GenerationJob.JobType.AUDIO_GENERATION,
                status=GenerationJob.Status.PENDING,
                progress=0,
                payload={"provider_id": provider_id, "speaker_id": speaker_id},
            )
            queued.append(job)

        return Response(
            {
                "queued_count": len(queued),
                "skipped_count": skipped,
                "jobs": GenerationJobSerializer(queued, many=True).data,
            },
            status=status.HTTP_202_ACCEPTED,
        )


class SceneAudioStreamView(APIView):
    def get(self, request, pk):
        return SceneMediaView().get(request, pk=pk, kind="audio")


class ScenePreviewAudioView(APIView):
    def post(self, request, pk):
        try:
            scene = StoryboardScene.objects.get(pk=pk)
        except StoryboardScene.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Scene not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        if not scene.audio_file_path:
            return Response(
                {"error": {"status": 404, "message": "No narration audio generated yet."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                "scene_id": str(scene.id),
                "audio_status": scene.audio_status,
                "actual_audio_duration_seconds": scene.actual_audio_duration_seconds,
                "audio_url": f"/api/scenes/{scene.id}/audio/",
            }
        )


class TTSProviderSpeakersView(APIView):
    def get(self, request, provider_id: str):
        registry = build_default_tts_registry()
        try:
            provider = registry.get(provider_id)
        except KeyError:
            return Response(
                {"error": {"status": 404, "message": f"Unknown TTS provider '{provider_id}'."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                "provider_id": provider_id,
                "speakers": [s.to_dict() for s in provider.list_speakers()],
            }
        )


class TTSProviderRuntimeStatusView(APIView):
    """Live model-load lifecycle cue (e.g., unloaded / loading / loaded / generating)."""

    def get(self, request, provider_id: str):
        registry = build_default_tts_registry()
        try:
            provider = registry.get(provider_id)
        except KeyError:
            return Response(
                {"error": {"status": 404, "message": f"Unknown TTS provider '{provider_id}'."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        if hasattr(provider, "get_runtime_status"):
            return Response({"provider_id": provider_id, **provider.get_runtime_status()})
        st = provider.get_status()
        return Response(
            {
                "provider_id": provider_id,
                "reachable": st.available,
                "model_state": "ready" if st.available else "unconfigured",
                "model_loaded": st.available,
                "idle_seconds_remaining": None,
                "idle_timeout_seconds": None,
                "device": None,
                "last_error": None,
            }
        )


class TTSProviderUnloadView(APIView):
    """Manually release heavy TTS model weights from unified memory."""

    def post(self, request, provider_id: str):
        registry = build_default_tts_registry()
        try:
            provider = registry.get(provider_id)
        except KeyError:
            return Response(
                {"error": {"status": 404, "message": f"Unknown TTS provider '{provider_id}'."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        if not hasattr(provider, "unload_model"):
            return Response(
                {"error": {"status": 400, "message": f"Provider '{provider_id}' does not support manual unloading."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            result = provider.unload_model()
            return Response({"provider_id": provider_id, **result})
        except Exception as exc:
            return Response(
                {"error": {"status": 502, "message": str(exc)}},
                status=status.HTTP_502_BAD_GATEWAY,
            )


class TTSPlaygroundView(APIView):
    """Synthesize a quick test phrase directly and stream back canonical WAV bytes."""

    def post(self, request):
        provider_id = str(request.data.get("provider_id") or "").strip()
        text = str(request.data.get("text") or "").strip()
        speaker_id = str(request.data.get("speaker_id") or "").strip() or None
        language = str(request.data.get("language") or "hinglish").strip()
        style = str(request.data.get("style") or "").strip()

        if not provider_id:
            return Response(
                {"error": {"status": 400, "message": "provider_id is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not text:
            return Response(
                {"error": {"status": 400, "message": "Enter some text to synthesize."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(text) > 1500:
            return Response(
                {"error": {"status": 400, "message": "Playground text must be 1,500 characters or less."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            speed = max(0.5, min(2.0, float(request.data.get("speed", 1.0))))
        except (TypeError, ValueError):
            speed = 1.0

        extra_options: dict = {}
        if style:
            extra_options["style"] = style
        if request.data.get("temperature") is not None:
            try:
                extra_options["temperature"] = max(0.0, min(1.5, float(request.data["temperature"])))
            except (TypeError, ValueError):
                pass
        if request.data.get("top_p") is not None:
            try:
                extra_options["top_p"] = max(0.1, min(1.0, float(request.data["top_p"])))
            except (TypeError, ValueError):
                pass

        registry = build_default_tts_registry()
        try:
            provider = registry.get(provider_id)
        except KeyError:
            return Response(
                {"error": {"status": 404, "message": f"Unknown TTS provider '{provider_id}'."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        st = provider.get_status()
        if not st.available:
            return Response(
                {"error": {"status": 400, "message": st.message}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        t0 = time.monotonic()
        try:
            with tempfile.TemporaryDirectory(prefix="studio_playground_") as tmp_dir:
                out_wav = Path(tmp_dir) / "sample.wav"
                result = provider.synthesize(
                    SynthesisRequest(
                        text=text,
                        output_path=out_wav,
                        language=language,
                        speaker_id=speaker_id,
                        speed=speed,
                        extra_options=extra_options,
                    )
                )
                wav_bytes = out_wav.read_bytes()
        except TTSUnavailableError as exc:
            return Response(
                {"error": {"status": 400, "message": str(exc)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as exc:
            return Response(
                {"error": {"status": 502, "message": str(exc)}},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        elapsed = round(time.monotonic() - t0, 2)
        resp = HttpResponse(wav_bytes, content_type="audio/wav")
        resp["Content-Length"] = str(len(wav_bytes))
        resp["Cache-Control"] = "no-store"
        resp["X-Audio-Duration-Seconds"] = f"{result.duration_seconds:.3f}"
        resp["X-Elapsed-Seconds"] = f"{elapsed:.2f}"
        resp["X-Sample-Rate"] = str(result.sample_rate)
        resp["X-Provider-Id"] = result.provider_id
        resp["X-Speaker-Id"] = result.speaker_id or ""
        return resp


class ProjectRenderExportView(APIView):
    def post(self, request, pk):
        try:
            project = Project.objects.get(pk=pk)
        except Project.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not project.storyboard_scenes.exists():
            return Response(
                {"error": {"status": 400, "message": "Project has no scenes to render."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if project.jobs.filter(
            job_type=GenerationJob.JobType.FINAL_EXPORT,
            status__in=[GenerationJob.Status.PENDING, GenerationJob.Status.RUNNING],
        ).exists():
            return Response(
                {
                    "error": {
                        "status": 409,
                        "message": "A final export job is already queued or running for this project.",
                    }
                },
                status=status.HTTP_409_CONFLICT,
            )

        quality = str(request.data.get("quality") or "final")
        if quality not in {"final", "draft"}:
            return Response(
                {"error": {"status": 400, "message": "quality must be 'final' or 'draft'."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            padding_seconds = max(0.0, min(3.0, float(request.data.get("padding_seconds", 0.3))))
        except (TypeError, ValueError):
            padding_seconds = 0.3

        tts_provider_id = request.data.get("tts_provider_id")
        speaker_id = request.data.get("speaker_id")

        # Fail fast if any scene lacks an audio file AND the selected TTS provider is unavailable
        missing_audio = project.storyboard_scenes.filter(audio_file_path="").exists()
        if missing_audio:
            first_missing = project.storyboard_scenes.filter(audio_file_path="").first()
            eff_provider, _, _ = resolve_tts_selection(
                first_missing,
                override_provider=tts_provider_id,
                override_speaker=speaker_id,
            )
            tts_status = build_default_tts_registry().get(eff_provider).get_status()
            if not tts_status.available:
                return Response(
                    {
                        "error": {
                            "status": 400,
                            "message": (
                                f"Some scenes are missing narration WAVs and {tts_status.display_name} "
                                f"is unavailable. Switch to macOS Say or Kokoro, or generate audio first."
                            ),
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        job = GenerationJob.objects.create(
            project=project,
            job_type=GenerationJob.JobType.FINAL_EXPORT,
            status=GenerationJob.Status.PENDING,
            progress=0,
            payload={
                "quality": quality,
                "padding_seconds": padding_seconds,
                "width": project.export_width if quality == "final" else 1280,
                "height": project.export_height if quality == "final" else 720,
                "fps": project.export_fps if quality == "final" else 30,
                "tts_provider_id": tts_provider_id,
                "speaker_id": speaker_id,
            },
        )
        return Response(GenerationJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)


class ProjectExportStatusView(APIView):
    def get(self, request, pk):
        try:
            project = Project.objects.get(pk=pk)
        except Project.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        latest_completed = (
            project.jobs.filter(
                job_type=GenerationJob.JobType.FINAL_EXPORT,
                status=GenerationJob.Status.COMPLETED,
            )
            .order_by("-completed_at")
            .first()
        )
        latest_job = (
            project.jobs.filter(job_type=GenerationJob.JobType.FINAL_EXPORT)
            .order_by("-created_at")
            .first()
        )

        export_rel = (latest_completed.result or {}).get("export_file_path") if latest_completed else None
        available = False
        if export_rel:
            try:
                export_path = resolve_storage_path(export_rel)
                available = export_path.exists() and export_path.stat().st_size > 0
            except PathTraversalError:
                available = False

        return Response(
            {
                "project_id": str(project.id),
                "available": available,
                "video_url": f"/api/projects/{project.id}/export/media/" if available else None,
                "download_url": (
                    f"/api/projects/{project.id}/export/media/?download=1" if available else None
                ),
                "metadata": latest_completed.result if (available and latest_completed) else None,
                "latest_job": GenerationJobSerializer(latest_job).data if latest_job else None,
            }
        )


class ProjectExportMediaView(APIView):
    def get(self, request, pk):
        try:
            project = Project.objects.get(pk=pk)
        except Project.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        latest_completed = (
            project.jobs.filter(
                job_type=GenerationJob.JobType.FINAL_EXPORT,
                status=GenerationJob.Status.COMPLETED,
            )
            .order_by("-completed_at")
            .first()
        )
        export_rel = (latest_completed.result or {}).get("export_file_path") if latest_completed else None
        if not export_rel:
            return Response(
                {"error": {"status": 404, "message": "No completed export available yet."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            file_path = resolve_storage_path(export_rel)
        except PathTraversalError:
            return Response(
                {"error": {"status": 403, "message": "Invalid export path."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        if not file_path.exists():
            return Response(
                {"error": {"status": 404, "message": "Export file missing on disk."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        resp = _stream_file_with_range(request, file_path, "video/mp4")
        if request.query_params.get("download") == "1":
            safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", project.title).strip("_") or "video"
            resp["Content-Disposition"] = f'attachment; filename="{safe_slug}.mp4"'
        return resp
