from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from apps.jobs.models import GenerationJob
from apps.projects.models import Project
from apps.providers.models import ProviderConfiguration
from core.ai import generate_structured_output, get_active_llm_config
from core.ai.storyboard_prompts import (
    build_full_storyboard_prompt,
    build_scene_regen_prompt,
    build_storyboard_system_prompt,
)
from core.manim_engine.schemas import GeneratedStoryboard, SingleSceneRegeneration
from .models import StoryboardScene


def reindex_project_scenes(project: Project) -> None:
    scenes = list(project.storyboard_scenes.all().order_by("position", "created_at"))
    to_update = []
    for idx, scene in enumerate(scenes):
        if scene.position != idx:
            scene.position = idx
            to_update.append(scene)
    if to_update:
        StoryboardScene.objects.bulk_update(to_update, ["position"])


def execute_storyboard_generation_job(job: GenerationJob) -> None:
    """Execute an async storyboard_generation job (full storyboard or single scene)."""
    project = Project.objects.get(pk=job.project_id)
    payload = job.payload or {}
    provider_id = payload.get("provider_id")
    extra_instructions = str(payload.get("instructions") or "")
    target_scene_id = payload.get("scene_id") or (str(job.scene_id) if job.scene_id else None)

    job.progress = 15
    job.save(update_fields=["progress"])

    if provider_id:
        config = ProviderConfiguration.objects.filter(
            category=ProviderConfiguration.Category.LLM,
            provider_id=provider_id,
        ).first()
        if config is None:
            raise ValueError(f"LLM provider '{provider_id}' not found in Settings.")
    else:
        config = get_active_llm_config()

    system_prompt = build_storyboard_system_prompt(
        engine=getattr(project, "render_engine", "2d") or "2d"
    )

    if target_scene_id:
        target = StoryboardScene.objects.get(pk=target_scene_id, project=project)
        all_scenes = list(project.storyboard_scenes.all().order_by("position", "created_at"))
        user_prompt = build_scene_regen_prompt(
            project=project,
            target_scene=target,
            all_scenes=all_scenes,
            extra_instructions=extra_instructions,
        )
        job.progress = 35
        job.save(update_fields=["progress"])

        parsed, meta = generate_structured_output(
            config=config,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            schema_cls=SingleSceneRegeneration,
            max_repair_attempts=2,
        )

        job.refresh_from_db(fields=["status"])
        if job.status == GenerationJob.Status.CANCELLED:
            return

        sc = parsed.scene
        with transaction.atomic():
            target.title = sc.title
            target.narration = sc.narration
            target.visual_objective = sc.visual_objective
            target.template_id = sc.template_id
            target.visual_config = sc.visual_config
            target.transition_config = sc.transition.model_dump()
            target.estimated_duration_seconds = sc.estimated_duration_seconds
            target.audio_status = StoryboardScene.AssetStatus.PENDING
            target.video_status = StoryboardScene.AssetStatus.PENDING
            target.save(
                update_fields=[
                    "title",
                    "narration",
                    "visual_objective",
                    "template_id",
                    "visual_config",
                    "transition_config",
                    "estimated_duration_seconds",
                    "audio_status",
                    "video_status",
                    "updated_at",
                ]
            )
            if project.status == Project.Status.STORYBOARD_READY:
                project.status = Project.Status.SCRIPT_READY
                project.save(update_fields=["status", "updated_at"])

            job.status = GenerationJob.Status.COMPLETED
            job.progress = 100
            job.result = {"mode": "scene", "scene_id": str(target.id), **meta}
            job.completed_at = timezone.now()
            job.save(update_fields=["status", "progress", "result", "completed_at"])
        return

    sections = list(project.script_sections.all().order_by("position", "created_at"))
    if not sections:
        raise ValueError("Cannot generate a storyboard because the project has no script sections.")

    user_prompt = build_full_storyboard_prompt(
        project=project,
        sections=sections,
        extra_instructions=extra_instructions,
    )
    job.progress = 35
    job.save(update_fields=["progress"])

    parsed, meta = generate_structured_output(
        config=config,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        schema_cls=GeneratedStoryboard,
        max_repair_attempts=2,
    )

    job.refresh_from_db(fields=["status"])
    if job.status == GenerationJob.Status.CANCELLED:
        return

    with transaction.atomic():
        project.storyboard_scenes.all().delete()
        created = [
            StoryboardScene(
                project=project,
                title=sc.title,
                narration=sc.narration,
                visual_objective=sc.visual_objective,
                template_id=sc.template_id,
                visual_config=sc.visual_config,
                transition_config=sc.transition.model_dump(),
                estimated_duration_seconds=sc.estimated_duration_seconds,
                position=idx,
            )
            for idx, sc in enumerate(parsed.scenes)
        ]
        StoryboardScene.objects.bulk_create(created)

        if project.status == Project.Status.STORYBOARD_READY:
            project.status = Project.Status.SCRIPT_READY
            project.save(update_fields=["status", "updated_at"])

        job.status = GenerationJob.Status.COMPLETED
        job.progress = 100
        job.result = {
            "mode": "full",
            "scene_count": len(created),
            "total_duration_seconds": round(
                sum(s.estimated_duration_seconds for s in created), 2
            ),
            **meta,
        }
        job.completed_at = timezone.now()
        job.save(update_fields=["status", "progress", "result", "completed_at"])
