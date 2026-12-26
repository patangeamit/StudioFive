from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from apps.jobs.models import GenerationJob
from apps.projects.models import Project
from apps.providers.models import ProviderConfiguration
from core.ai import generate_structured_output, get_active_llm_config
from core.ai.prompts import (
    build_full_script_prompt,
    build_script_system_prompt,
    build_section_regen_prompt,
)
from core.ai.schemas import GeneratedScript, SingleSectionRegeneration
from .models import ScriptSection


def execute_script_generation_job(job: GenerationJob) -> None:
    """Run a script_generation job (full script or single section regeneration)."""
    project = Project.objects.get(pk=job.project_id)
    payload = job.payload or {}
    provider_id = payload.get("provider_id")
    extra_instructions = str(payload.get("instructions") or "")
    target_section_id = payload.get("section_id")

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

    system_prompt = build_script_system_prompt()

    if target_section_id:
        target = ScriptSection.objects.get(pk=target_section_id, project=project)
        all_sections = list(project.script_sections.all().order_by("position", "created_at"))
        user_prompt = build_section_regen_prompt(
            project=project,
            target_section=target,
            all_sections=all_sections,
            extra_instructions=extra_instructions,
        )
        job.progress = 35
        job.save(update_fields=["progress"])

        parsed, meta = generate_structured_output(
            config=config,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            schema_cls=SingleSectionRegeneration,
            max_repair_attempts=2,
        )

        # Respect cancellation before committing generated content
        job.refresh_from_db(fields=["status"])
        if job.status == GenerationJob.Status.CANCELLED:
            return

        sec = parsed.section
        with transaction.atomic():
            target.title = sec.title
            target.content = sec.content
            target.estimated_duration_seconds = sec.estimated_duration_seconds
            target.key_concepts = sec.key_concepts
            target.explanation_objectives = sec.explanation_objectives
            target.save(
                update_fields=[
                    "title",
                    "content",
                    "estimated_duration_seconds",
                    "key_concepts",
                    "explanation_objectives",
                    "updated_at",
                ]
            )
            project.status = Project.Status.DRAFT
            project.save(update_fields=["status", "updated_at"])

            job.status = GenerationJob.Status.COMPLETED
            job.progress = 100
            job.result = {
                "mode": "section",
                "section_id": str(target.id),
                **meta,
            }
            job.completed_at = timezone.now()
            job.save(update_fields=["status", "progress", "result", "completed_at"])
        return

    # Full script generation
    user_prompt = build_full_script_prompt(project=project, extra_instructions=extra_instructions)
    job.progress = 35
    job.save(update_fields=["progress"])

    parsed, meta = generate_structured_output(
        config=config,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        schema_cls=GeneratedScript,
        max_repair_attempts=2,
    )

    job.refresh_from_db(fields=["status"])
    if job.status == GenerationJob.Status.CANCELLED:
        return

    with transaction.atomic():
        project.script_sections.all().delete()
        created_sections = [
            ScriptSection(
                project=project,
                title=sec.title,
                content=sec.content,
                estimated_duration_seconds=sec.estimated_duration_seconds,
                key_concepts=sec.key_concepts,
                explanation_objectives=sec.explanation_objectives,
                position=idx,
            )
            for idx, sec in enumerate(parsed.sections)
        ]
        ScriptSection.objects.bulk_create(created_sections)

        project.status = Project.Status.DRAFT
        project.save(update_fields=["status", "updated_at"])

        job.status = GenerationJob.Status.COMPLETED
        job.progress = 100
        job.result = {
            "mode": "full",
            "section_count": len(created_sections),
            "total_duration_seconds": round(
                sum(s.estimated_duration_seconds for s in created_sections), 2
            ),
            **meta,
        }
        job.completed_at = timezone.now()
        job.save(update_fields=["status", "progress", "result", "completed_at"])
