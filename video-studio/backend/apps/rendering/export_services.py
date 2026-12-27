from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone as dt_timezone
from pathlib import Path
from django.conf import settings
from django.utils import timezone
from apps.jobs.models import GenerationJob
from apps.projects.models import Project
from apps.storyboards.models import StoryboardScene
from core.manim_engine.runner import render_scene_subprocess
from core.media.audio import probe_audio_info
from core.media.video import concat_scene_segments, normalize_and_mux_scene
from core.paths import resolve_storage_path
from core.three_engine.runner import render_three_scene_subprocess
from core.three_engine.schemas import THREE_TEMPLATE_PARAM_MODELS
from core.tts import SynthesisRequest, TTSUnavailableError, build_default_tts_registry
from .audio_services import compute_audio_hash, resolve_tts_selection
from .services import compute_scene_video_hash


def _segment_hash(
    *,
    video_hash: str,
    audio_hash: str,
    width: int,
    height: int,
    fps: int,
    padding_seconds: float,
) -> str:
    payload = json.dumps(
        {
            "v": video_hash,
            "a": audio_hash,
            "w": width,
            "h": height,
            "fps": fps,
            "pad": round(float(padding_seconds), 3),
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def execute_final_export_job(job: GenerationJob) -> None:
    """Audio-first full export pipeline:
    1. Ensure every scene has verified narration WAV (reuse cache or synthesize).
    2. Measure exact WAV duration via ffprobe (`target_duration = audio + padding`).
    3. Render high-quality (or draft) Manim animation matched to `target_duration`.
    4. Normalize/re-encode & mux each scene segment to exact A/V sync & canonical codecs.
    5. Concatenate all segments into final MP4 and verify with ffprobe.
    """
    project = Project.objects.get(pk=job.project_id)
    scenes = list(project.storyboard_scenes.all().order_by("position", "created_at"))
    if not scenes:
        raise ValueError("Cannot export a project with no storyboard scenes.")

    payload = job.payload or {}
    quality = str(payload.get("quality") or "final")
    padding_seconds = max(0.0, min(3.0, float(payload.get("padding_seconds", 0.3))))

    if quality == "draft":
        if getattr(project, "render_engine", "2d") == "3d" and project.export_height > project.export_width:
            width, height, fps = 720, 1280, 30
        else:
            width, height, fps = 1280, 720, 30
    else:
        width = int(payload.get("width") or project.export_width)
        height = int(payload.get("height") or project.export_height)
        fps = int(payload.get("fps") or project.export_fps)

    project.status = Project.Status.RENDERING
    project.save(update_fields=["status", "updated_at"])

    storage_root = Path(settings.STUDIO_STORAGE_DIR).resolve()
    registry = build_default_tts_registry()

    def _is_cancelled() -> bool:
        return GenerationJob.objects.filter(
            pk=job.pk, status=GenerationJob.Status.CANCELLED
        ).exists()

    segment_paths: list[Path] = []
    total_scenes = len(scenes)
    scene_summaries: list[dict] = []

    try:
        for idx, scene in enumerate(scenes):
            if _is_cancelled():
                project.status = Project.Status.STORYBOARD_READY
                project.save(update_fields=["status", "updated_at"])
                return

            base_pct = int((idx / total_scenes) * 85)
            job.progress = max(5, base_pct)
            job.save(update_fields=["progress"])

            # Step 1: Resolve/reuse narration WAV
            provider_id, speaker_id, speed = resolve_tts_selection(
                scene,
                override_provider=payload.get("tts_provider_id"),
                override_speaker=payload.get("speaker_id"),
            )
            audio_hash = compute_audio_hash(
                provider_id=provider_id,
                speaker_id=speaker_id,
                language=project.language,
                speed=speed,
                narration=scene.narration,
            )

            audio_path: Path | None = None
            if scene.audio_file_path:
                candidate = resolve_storage_path(scene.audio_file_path)
                if candidate.exists() and candidate.stat().st_size > 0:
                    audio_path = candidate

            if audio_path is None:
                if not scene.narration.strip():
                    raise ValueError(
                        f"Scene {idx + 1} ('{scene.title}') has no narration text or audio."
                    )
                tts_provider = registry.get(provider_id)
                tts_status = tts_provider.get_status()
                if not tts_status.available:
                    scene.audio_status = StoryboardScene.AssetStatus.UNAVAILABLE
                    scene.save(update_fields=["audio_status", "updated_at"])
                    raise TTSUnavailableError(
                        f"Scene {idx + 1} ('{scene.title}') needs narration audio, but "
                        f"{tts_status.display_name} is unavailable: {tts_status.message}"
                    )
                audio_path = resolve_storage_path(
                    f"audio/{scene.id}_{audio_hash}.wav", project_id=str(project.id)
                )
                synth_res = tts_provider.synthesize(
                    SynthesisRequest(
                        text=scene.narration,
                        output_path=audio_path,
                        language=project.language,
                        speaker_id=speaker_id or None,
                        speed=speed,
                    )
                )
                scene.audio_file_path = str(audio_path.resolve().relative_to(storage_root))
                scene.audio_hash = audio_hash
                scene.actual_audio_duration_seconds = synth_res.duration_seconds
                scene.audio_status = StoryboardScene.AssetStatus.READY
                scene.save(
                    update_fields=[
                        "audio_file_path",
                        "audio_hash",
                        "actual_audio_duration_seconds",
                        "audio_status",
                        "updated_at",
                    ]
                )

            # Step 2: Audio duration + padding is the timing source of truth
            audio_info = probe_audio_info(audio_path)
            target_duration = round(audio_info.duration_seconds + padding_seconds, 3)

            # Step 3: Render animation video sized to exact target_duration (cached by hash)
            is_3d = (
                getattr(project, "render_engine", "2d") == "3d"
                or scene.template_id in THREE_TEMPLATE_PARAM_MODELS
            )
            video_hash = compute_scene_video_hash(
                template_id=scene.template_id,
                visual_config=scene.visual_config,
                theme_id=project.theme_id,
                duration_seconds=target_duration,
                width=width,
                height=height,
                fps=fps,
                engine="3d" if is_3d else "2d",
            )
            raw_video_path = resolve_storage_path(
                f"renders/{scene.id}_{video_hash}.mp4", project_id=str(project.id)
            )
            if not (raw_video_path.exists() and raw_video_path.stat().st_size > 0):
                scene.video_status = StoryboardScene.AssetStatus.GENERATING
                scene.save(update_fields=["video_status", "updated_at"])
                if is_3d:
                    render_three_scene_subprocess(
                        template_id=scene.template_id,
                        visual_config=scene.visual_config,
                        theme_id=project.theme_id,
                        output_path=raw_video_path,
                        duration_seconds=target_duration,
                        width=width,
                        height=height,
                        fps=fps,
                        quality=quality,
                        timeout_seconds=420.0,
                        is_cancelled=_is_cancelled,
                    )
                else:
                    render_scene_subprocess(
                        template_id=scene.template_id,
                        visual_config=scene.visual_config,
                        theme_id=project.theme_id,
                        output_path=raw_video_path,
                        duration_seconds=target_duration,
                        width=width,
                        height=height,
                        fps=fps,
                        quality=quality,
                        timeout_seconds=420.0,
                        is_cancelled=_is_cancelled,
                    )

            scene.video_file_path = str(raw_video_path.resolve().relative_to(storage_root))
            scene.video_hash = video_hash
            scene.video_status = StoryboardScene.AssetStatus.READY
            scene.actual_audio_duration_seconds = audio_info.duration_seconds
            scene.save(
                update_fields=[
                    "video_file_path",
                    "video_hash",
                    "video_status",
                    "actual_audio_duration_seconds",
                    "updated_at",
                ]
            )

            # Step 4: Normalize, re-encode if needed, and mux exact A/V sync
            seg_hash = _segment_hash(
                video_hash=video_hash,
                audio_hash=scene.audio_hash or audio_hash,
                width=width,
                height=height,
                fps=fps,
                padding_seconds=padding_seconds,
            )
            segment_path = resolve_storage_path(
                f"segments/{scene.id}_{seg_hash}.mp4", project_id=str(project.id)
            )
            seg_info = normalize_and_mux_scene(
                video_path=raw_video_path,
                audio_path=audio_path,
                output_path=segment_path,
                width=width,
                height=height,
                fps=fps,
                padding_seconds=padding_seconds,
            )
            segment_paths.append(segment_path)
            scene_summaries.append(
                {
                    "scene_id": str(scene.id),
                    "title": scene.title,
                    "audio_duration_seconds": audio_info.duration_seconds,
                    "segment_duration_seconds": seg_info.duration_seconds,
                }
            )

            job.progress = min(88, int(((idx + 1) / total_scenes) * 85))
            job.save(update_fields=["progress"])

        if _is_cancelled():
            project.status = Project.Status.STORYBOARD_READY
            project.save(update_fields=["status", "updated_at"])
            return

        # Step 5: Concatenate all synced canonical segments into final MP4
        stamp = datetime.now(dt_timezone.utc).strftime("%Y%m%d_%H%M%S")
        export_path = resolve_storage_path(
            f"exports/final_{stamp}.mp4", project_id=str(project.id)
        )
        final_info = concat_scene_segments(
            segment_paths=segment_paths,
            output_path=export_path,
            width=width,
            height=height,
            fps=fps,
        )

        export_rel = str(export_path.resolve().relative_to(storage_root))
        project.status = Project.Status.COMPLETED
        project.current_stage = Project.Stage.EXPORT
        project.save(update_fields=["status", "current_stage", "updated_at"])

        job.status = GenerationJob.Status.COMPLETED
        job.progress = 100
        job.result = {
            "export_file_path": export_rel,
            "size_bytes": export_path.stat().st_size,
            "duration_seconds": final_info.duration_seconds,
            "width": final_info.width,
            "height": final_info.height,
            "fps": final_info.fps,
            "quality": quality,
            "padding_seconds": padding_seconds,
            "scene_count": len(segment_paths),
            "scenes": scene_summaries,
        }
        job.completed_at = timezone.now()
        job.save(update_fields=["status", "progress", "result", "completed_at"])

    except InterruptedError:
        project.status = Project.Status.STORYBOARD_READY
        project.save(update_fields=["status", "updated_at"])
        return
    except Exception:
        project.status = Project.Status.FAILED
        project.save(update_fields=["status", "updated_at"])
        raise
