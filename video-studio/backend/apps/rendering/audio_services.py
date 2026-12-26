from __future__ import annotations

import hashlib
import json
from pathlib import Path
from django.conf import settings
from django.utils import timezone
from apps.jobs.models import GenerationJob
from apps.providers.models import ProviderConfiguration
from apps.storyboards.models import StoryboardScene
from core.paths import resolve_storage_path
from core.tts import SynthesisRequest, TTSUnavailableError, build_default_tts_registry


def resolve_tts_selection(scene: StoryboardScene, override_provider: str | None = None, override_speaker: str | None = None) -> tuple[str, str, float]:
    """Resolve effective (provider_id, speaker_id, speed) preferring active Settings over stale defaults."""
    active_cfg = ProviderConfiguration.objects.filter(
        category=ProviderConfiguration.Category.TTS,
        is_active=True,
    ).first()

    if override_provider:
        provider_id = override_provider
    elif scene.project.tts_provider_id:
        provider_id = scene.project.tts_provider_id
    elif active_cfg:
        provider_id = active_cfg.provider_id
    else:
        provider_id = "indic_speak"

    cfg = ProviderConfiguration.objects.filter(
        category=ProviderConfiguration.Category.TTS,
        provider_id=provider_id,
    ).first()

    speaker_id = (
        override_speaker
        or scene.project.speaker_id
        or (cfg.default_speaker if cfg else "")
        or ""
    ).strip()

    speed = float((cfg.settings or {}).get("speed", 1.0)) if cfg else 1.0
    return provider_id, speaker_id, max(0.5, min(2.0, speed))


def compute_audio_hash(
    *,
    provider_id: str,
    speaker_id: str,
    language: str,
    speed: float,
    narration: str,
) -> str:
    payload = json.dumps(
        {
            "provider_id": provider_id,
            "speaker_id": speaker_id,
            "language": language,
            "speed": round(float(speed), 3),
            "narration": narration.strip(),
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def execute_audio_generation_job(job: GenerationJob) -> None:
    if not job.scene_id:
        raise ValueError("AUDIO_GENERATION job is missing scene reference.")

    scene = StoryboardScene.objects.select_related("project").get(pk=job.scene_id)
    project = scene.project
    payload = job.payload or {}

    if not scene.narration.strip():
        scene.audio_status = StoryboardScene.AssetStatus.FAILED
        scene.save(update_fields=["audio_status", "updated_at"])
        raise ValueError("Scene narration is empty.")

    provider_id, speaker_id, speed = resolve_tts_selection(
        scene,
        override_provider=payload.get("provider_id"),
        override_speaker=payload.get("speaker_id"),
    )

    registry = build_default_tts_registry()
    provider = registry.get(provider_id)
    status_info = provider.get_status()
    if not status_info.available:
        scene.audio_status = StoryboardScene.AssetStatus.UNAVAILABLE
        scene.save(update_fields=["audio_status", "updated_at"])
        raise TTSUnavailableError(status_info.message)

    audio_hash = compute_audio_hash(
        provider_id=provider_id,
        speaker_id=speaker_id,
        language=project.language,
        speed=speed,
        narration=scene.narration,
    )
    rel_path = f"audio/{scene.id}_{audio_hash}.wav"
    output_path = resolve_storage_path(rel_path, project_id=str(project.id))

    scene.audio_status = StoryboardScene.AssetStatus.GENERATING
    scene.save(update_fields=["audio_status", "updated_at"])
    job.progress = 25
    job.save(update_fields=["progress"])

    try:
        if output_path.exists() and output_path.stat().st_size > 0 and scene.audio_hash == audio_hash and scene.actual_audio_duration_seconds:
            duration_seconds = float(scene.actual_audio_duration_seconds)
            sample_rate = 24000
            cache_hit = True
        else:
            result = provider.synthesize(
                SynthesisRequest(
                    text=scene.narration,
                    output_path=output_path,
                    language=project.language,
                    speaker_id=speaker_id or None,
                    speed=speed,
                )
            )
            duration_seconds = result.duration_seconds
            sample_rate = result.sample_rate
            cache_hit = False
    except TTSUnavailableError:
        scene.audio_status = StoryboardScene.AssetStatus.UNAVAILABLE
        scene.save(update_fields=["audio_status", "updated_at"])
        raise
    except Exception:
        scene.audio_status = StoryboardScene.AssetStatus.FAILED
        scene.save(update_fields=["audio_status", "updated_at"])
        raise

    if not output_path.exists() or output_path.stat().st_size == 0:
        scene.audio_status = StoryboardScene.AssetStatus.FAILED
        scene.save(update_fields=["audio_status", "updated_at"])
        raise RuntimeError("Generated WAV file is missing or empty.")

    storage_root = Path(settings.STUDIO_STORAGE_DIR).resolve()
    stored_rel = str(output_path.resolve().relative_to(storage_root))

    scene.audio_file_path = stored_rel
    scene.audio_hash = audio_hash
    scene.actual_audio_duration_seconds = duration_seconds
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

    job.status = GenerationJob.Status.COMPLETED
    job.progress = 100
    job.result = {
        "scene_id": str(scene.id),
        "provider_id": provider_id,
        "speaker_id": speaker_id,
        "cache_hit": cache_hit,
        "audio_file_path": stored_rel,
        "duration_seconds": duration_seconds,
        "sample_rate": sample_rate,
        "size_bytes": output_path.stat().st_size,
    }
    job.completed_at = timezone.now()
    job.save(update_fields=["status", "progress", "result", "completed_at"])
