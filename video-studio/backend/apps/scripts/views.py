from __future__ import annotations

from django.db import transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.jobs.models import GenerationJob
from apps.jobs.serializers import GenerationJobSerializer
from apps.projects.models import Project
from core.ai import LLMConfigError, get_active_llm_config, resolve_api_key
from core.ai.prompts import (
    build_full_script_prompt,
    build_script_system_prompt,
    build_section_regen_prompt,
)
from core.ai.schemas import GeneratedScript, SingleSectionRegeneration
from core.ai.validation import format_validation_error, validate_structured_json
from apps.providers.models import ProviderConfiguration
from .models import ScriptSection
from .serializers import ScriptSectionSerializer


def _get_project(pk) -> Project | None:
    try:
        return Project.objects.get(pk=pk)
    except Project.DoesNotExist:
        return None


def _script_payload(project: Project) -> dict:
    sections = list(project.script_sections.all().order_by("position", "created_at"))
    total_duration = round(sum(s.estimated_duration_seconds for s in sections), 2)
    return {
        "project_id": str(project.id),
        "project_status": project.status,
        "section_count": len(sections),
        "total_duration_seconds": total_duration,
        "sections": ScriptSectionSerializer(sections, many=True).data,
    }


class ProjectScriptView(APIView):
    def get(self, request, pk):
        project = _get_project(pk)
        if project is None:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(_script_payload(project))

    def patch(self, request, pk):
        project = _get_project(pk)
        if project is None:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        incoming = request.data.get("sections")
        if not isinstance(incoming, list):
            return Response(
                {"error": {"status": 400, "message": "Expected 'sections' array."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ScriptSectionSerializer(data=incoming, many=True)
        serializer.is_valid(raise_exception=True)
        validated_items = serializer.validated_data

        with transaction.atomic():
            existing_map = {str(s.id): s for s in project.script_sections.all()}
            kept_ids: set[str] = set()

            for idx, item in enumerate(validated_items):
                raw_id = item.get("id")
                sid = str(raw_id) if raw_id else None
                if sid and sid in existing_map:
                    sec = existing_map[sid]
                    sec.title = item["title"]
                    sec.content = item.get("content", "")
                    sec.key_concepts = item.get("key_concepts", [])
                    sec.explanation_objectives = item.get("explanation_objectives", [])
                    sec.estimated_duration_seconds = item.get("estimated_duration_seconds", 30.0)
                    sec.position = idx
                    sec.save()
                    kept_ids.add(sid)
                else:
                    created = ScriptSection.objects.create(
                        project=project,
                        title=item["title"],
                        content=item.get("content", ""),
                        key_concepts=item.get("key_concepts", []),
                        explanation_objectives=item.get("explanation_objectives", []),
                        estimated_duration_seconds=item.get("estimated_duration_seconds", 30.0),
                        position=idx,
                    )
                    kept_ids.add(str(created.id))

            # Remove sections deleted by user
            to_delete = [sid for sid in existing_map if sid not in kept_ids]
            if to_delete:
                ScriptSection.objects.filter(project=project, id__in=to_delete).delete()

            # Any edit returns approved script back to draft so user re-approves intentionally
            if project.status == Project.Status.SCRIPT_READY:
                project.status = Project.Status.DRAFT
            project.save(update_fields=["status", "updated_at"])

        return Response(_script_payload(project))


class ProjectGenerateScriptView(APIView):
    def post(self, request, pk):
        project = _get_project(pk)
        if project is None:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        provider_id = request.data.get("provider_id")
        section_id = request.data.get("section_id")
        instructions = str(request.data.get("instructions") or "").strip()
        confirm_overwrite = bool(request.data.get("confirm_overwrite", False))

        # Protect user edits from accidental overwrite
        if not section_id and project.script_sections.exists() and not confirm_overwrite:
            return Response(
                {
                    "error": {
                        "status": 409,
                        "message": "Existing script sections would be replaced. Confirm overwrite to regenerate.",
                    }
                },
                status=status.HTTP_409_CONFLICT,
            )

        if section_id and not project.script_sections.filter(pk=section_id).exists():
            return Response(
                {"error": {"status": 404, "message": "Script section not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Prevent duplicate concurrent script jobs for the same project
        if project.jobs.filter(
            job_type=GenerationJob.JobType.SCRIPT_GENERATION,
            status__in=[GenerationJob.Status.PENDING, GenerationJob.Status.RUNNING],
        ).exists():
            return Response(
                {
                    "error": {
                        "status": 409,
                        "message": "A script generation job is already queued or running for this project.",
                    }
                },
                status=status.HTTP_409_CONFLICT,
            )

        # Fail fast if LLM provider config is obviously incomplete
        try:
            if provider_id:
                config = ProviderConfiguration.objects.filter(
                    category=ProviderConfiguration.Category.LLM,
                    provider_id=provider_id,
                ).first()
                if config is None:
                    raise LLMConfigError(f"Unknown LLM provider '{provider_id}'.")
            else:
                config = get_active_llm_config()

            if config.provider_id == "manual":
                raise LLMConfigError(
                    "Active LLM provider is 'manual'. Use the Copy Prompt / Paste JSON workflow in the Script Editor."
                )
            if not config.model_name.strip():
                raise LLMConfigError(
                    f"Set a model name for {config.display_name} in Settings before generating."
                )
            if config.api_key_env_var and not resolve_api_key(config):
                raise LLMConfigError(
                    f"Missing {config.api_key_env_var} in video-studio/.env for {config.display_name}."
                )
        except LLMConfigError as exc:
            return Response(
                {"error": {"status": 400, "message": str(exc)}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        job = GenerationJob.objects.create(
            project=project,
            job_type=GenerationJob.JobType.SCRIPT_GENERATION,
            status=GenerationJob.Status.PENDING,
            progress=0,
            payload={
                "provider_id": config.provider_id,
                "model_name": config.model_name,
                "section_id": str(section_id) if section_id else None,
                "instructions": instructions,
            },
        )
        return Response(GenerationJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)


class ProjectApproveScriptView(APIView):
    def post(self, request, pk):
        project = _get_project(pk)
        if project is None:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        if not project.script_sections.exists():
            return Response(
                {"error": {"status": 400, "message": "Add or generate at least one script section first."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        project.status = Project.Status.SCRIPT_READY
        project.current_stage = Project.Stage.STORYBOARD
        project.save(update_fields=["status", "current_stage", "updated_at"])
        return Response(
            {
                "project_id": str(project.id),
                "status": project.status,
                "current_stage": project.current_stage,
            }
        )


class ProjectManualScriptPromptView(APIView):
    """Build the full system + user prompt so the user can copy/paste into any external LLM."""

    def post(self, request, pk):
        project = _get_project(pk)
        if project is None:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        section_id = request.data.get("section_id")
        instructions = str(request.data.get("instructions") or "").strip()
        system_prompt = build_script_system_prompt()

        if section_id:
            try:
                target = ScriptSection.objects.get(pk=section_id, project=project)
            except ScriptSection.DoesNotExist:
                return Response(
                    {"error": {"status": 404, "message": "Script section not found."}},
                    status=status.HTTP_404_NOT_FOUND,
                )
            all_sections = list(project.script_sections.all().order_by("position", "created_at"))
            user_prompt = build_section_regen_prompt(
                project=project,
                target_section=target,
                all_sections=all_sections,
                extra_instructions=instructions,
            )
            mode = "section"
        else:
            user_prompt = build_full_script_prompt(
                project=project,
                extra_instructions=instructions,
            )
            mode = "full"

        combined_prompt = (
            f"### SYSTEM INSTRUCTIONS\n{system_prompt}\n\n"
            f"### TASK\n{user_prompt}"
        )
        return Response(
            {
                "mode": mode,
                "section_id": str(section_id) if section_id else None,
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "combined_prompt": combined_prompt,
            }
        )


class ProjectManualScriptImportView(APIView):
    """Validate pasted JSON output against the Pydantic script schema and save atomically."""

    def post(self, request, pk):
        project = _get_project(pk)
        if project is None:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        raw_response = str(request.data.get("raw_response") or "")
        section_id = request.data.get("section_id")
        confirm_overwrite = bool(request.data.get("confirm_overwrite", False))

        if not raw_response.strip():
            return Response(
                {"error": {"status": 400, "message": "Paste the LLM JSON response before importing."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not section_id and project.script_sections.exists() and not confirm_overwrite:
            return Response(
                {
                    "error": {
                        "status": 409,
                        "message": "Existing script sections would be replaced. Confirm overwrite to import.",
                    }
                },
                status=status.HTTP_409_CONFLICT,
            )

        if section_id:
            try:
                target = ScriptSection.objects.get(pk=section_id, project=project)
            except ScriptSection.DoesNotExist:
                return Response(
                    {"error": {"status": 404, "message": "Script section not found."}},
                    status=status.HTTP_404_NOT_FOUND,
                )
            try:
                parsed = validate_structured_json(raw_response, SingleSectionRegeneration)
            except Exception as exc:
                return Response(
                    {
                        "error": {
                            "status": 400,
                            "message": f"Invalid section JSON:\n{format_validation_error(exc)}",
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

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
            return Response(_script_payload(project))

        # Full script import
        try:
            parsed = validate_structured_json(raw_response, GeneratedScript)
        except Exception as exc:
            return Response(
                {
                    "error": {
                        "status": 400,
                        "message": f"Invalid script JSON:\n{format_validation_error(exc)}",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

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

        return Response(_script_payload(project))
