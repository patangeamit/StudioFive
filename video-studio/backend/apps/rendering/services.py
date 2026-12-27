from __future__ import annotations

import hashlib
import json
from pathlib import Path
from django.conf import settings
from django.utils import timezone
from apps.jobs.models import GenerationJob
from apps.storyboards.models import StoryboardScene
from core.manim_engine.runner import render_scene_subprocess
from core.paths import resolve_storage_path
from core.three_engine.runner import render_three_scene_subprocess
from core.three_engine.schemas import THREE_TEMPLATE_PARAM_MODELS

PREVIEW_WIDTH = 854
PREVIEW_HEIGHT = 480
PREVIEW_FPS = 15

PREVIEW_3D_PORTRAIT = (540, 960, 24)
PREVIEW_3D_LANDSCAPE = (960, 540, 24)


def compute_scene_video_hash(
    *,
    template_id: str,
    visual_config: dict,
    theme_id: str,
    duration_seconds: float,
    width: int,
    height: int,
    fps: int,
    engine: str = "2d",
) -> str:
    payload = json.dumps(
        {
            "engine": engine,
            "template_id": template_id,
            "visual_config": visual_config,
            "theme_id": theme_id,
            "duration_seconds": round(float(duration_seconds), 2),
            "width": width,
            "height": height,
            "fps": fps,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def execute_scene_preview_job(job: GenerationJob) -> None:
    """Render a low-quality preview MP4 for one StoryboardScene (2D Manim or 3D Voxel)."""
    if not job.scene_id:
        raise ValueError("SCENE_PREVIEW job is missing scene reference.")

    scene = StoryboardScene.objects.select_related("project").get(pk=job.scene_id)
    project = scene.project
    is_3d = (
        getattr(project, "render_engine", "2d") == "3d"
        or scene.template_id in THREE_TEMPLATE_PARAM_MODELS
    )

    if is_3d:
        portrait = project.export_height > project.export_width
        width, height, fps = PREVIEW_3D_PORTRAIT if portrait else PREVIEW_3D_LANDSCAPE
        engine = "3d"
    else:
        width, height, fps = PREVIEW_WIDTH, PREVIEW_HEIGHT, PREVIEW_FPS
        engine = "2d"

    # Determine render duration (cap preview reasonably while preserving feel)
    target_duration = max(3.0, min(60.0, float(scene.estimated_duration_seconds)))
    render_hash = compute_scene_video_hash(
        template_id=scene.template_id,
        visual_config=scene.visual_config,
        theme_id=project.theme_id,
        duration_seconds=target_duration,
        width=width,
        height=height,
        fps=fps,
        engine=engine,
    )

    rel_path = f"previews/{scene.id}_{render_hash}.mp4"
    output_path = resolve_storage_path(rel_path, project_id=str(project.id))

    scene.video_status = StoryboardScene.AssetStatus.GENERATING
    scene.save(update_fields=["video_status", "updated_at"])

    job.progress = 20
    job.save(update_fields=["progress"])

    def _is_cancelled() -> bool:
        return GenerationJob.objects.filter(
            pk=job.pk, status=GenerationJob.Status.CANCELLED
        ).exists()

    try:
        # Reuse existing preview file when hash matches and file is intact
        if not (output_path.exists() and output_path.stat().st_size > 0):
            if is_3d:
                render_three_scene_subprocess(
                    template_id=scene.template_id,
                    visual_config=scene.visual_config,
                    theme_id=project.theme_id,
                    output_path=output_path,
                    duration_seconds=target_duration,
                    width=width,
                    height=height,
                    fps=fps,
                    quality="preview",
                    timeout_seconds=240.0,
                    is_cancelled=_is_cancelled,
                )
            else:
                render_scene_subprocess(
                    template_id=scene.template_id,
                    visual_config=scene.visual_config,
                    theme_id=project.theme_id,
                    output_path=output_path,
                    duration_seconds=target_duration,
                    width=width,
                    height=height,
                    fps=fps,
                    quality="preview",
                    timeout_seconds=180.0,
                    is_cancelled=_is_cancelled,
                )
            cache_hit = False
        else:
            cache_hit = True
    except InterruptedError:
        scene.video_status = StoryboardScene.AssetStatus.PENDING
        scene.save(update_fields=["video_status", "updated_at"])
        return
    except Exception:
        scene.video_status = StoryboardScene.AssetStatus.FAILED
        scene.save(update_fields=["video_status", "updated_at"])
        raise

    if _is_cancelled():
        scene.video_status = StoryboardScene.AssetStatus.PENDING
        scene.save(update_fields=["video_status", "updated_at"])
        return

    # Double-check output file exists and is non-empty before marking completed
    if not output_path.exists() or output_path.stat().st_size == 0:
        scene.video_status = StoryboardScene.AssetStatus.FAILED
        scene.save(update_fields=["video_status", "updated_at"])
        raise RuntimeError("Preview MP4 verification failed (missing or empty output).")

    storage_root = Path(settings.STUDIO_STORAGE_DIR).resolve()
    stored_rel = str(output_path.resolve().relative_to(storage_root))

    scene.preview_video_path = stored_rel
    scene.video_hash = render_hash
    scene.video_status = StoryboardScene.AssetStatus.READY
    scene.save(update_fields=["preview_video_path", "video_hash", "video_status", "updated_at"])

    job.status = GenerationJob.Status.COMPLETED
    job.progress = 100
    job.result = {
        "scene_id": str(scene.id),
        "engine": engine,
        "cache_hit": cache_hit,
        "preview_video_path": stored_rel,
        "size_bytes": output_path.stat().st_size,
        "width": width,
        "height": height,
        "fps": fps,
    }
    job.completed_at = timezone.now()
    job.save(update_fields=["status", "progress", "result", "completed_at"])
