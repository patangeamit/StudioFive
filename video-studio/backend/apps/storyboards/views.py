from __future__ import annotations

import copy
from django.db import transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.jobs.models import GenerationJob
from apps.jobs.serializers import GenerationJobSerializer
from apps.projects.models import Project
from apps.providers.models import ProviderConfiguration
from core.ai import LLMConfigError, get_active_llm_config, resolve_api_key
from core.ai.storyboard_prompts import (
    build_full_storyboard_prompt,
    build_scene_regen_prompt,
    build_storyboard_system_prompt,
)
from core.ai.validation import format_validation_error, validate_structured_json
from core.manim_engine.registry import TEMPLATE_SPECS
from core.manim_engine.schemas import GeneratedStoryboard, SingleSceneRegeneration
from core.three_engine.registry import THREE_TEMPLATE_SPECS
from .models import StoryboardScene
from .serializers import StoryboardSceneSerializer
from .services import reindex_project_scenes


def _get_project(pk) -> Project | None:
    try:
        return Project.objects.get(pk=pk)
    except Project.DoesNotExist:
        return None


def _storyboard_payload(project: Project) -> dict:
    scenes = list(project.storyboard_scenes.all().order_by("position", "created_at"))
    total_duration = round(sum(s.estimated_duration_seconds for s in scenes), 2)
    return {
        "project_id": str(project.id),
        "project_status": project.status,
        "scene_count": len(scenes),
        "total_duration_seconds": total_duration,
        "scenes": StoryboardSceneSerializer(scenes, many=True).data,
    }


class ProjectStoryboardView(APIView):
    def get(self, request, pk):
        project = _get_project(pk)
        if project is None:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(_storyboard_payload(project))

    def patch(self, request, pk):
        """Reorder scenes while preserving stable UUIDs."""
        project = _get_project(pk)
        if project is None:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        ordered_ids = request.data.get("scene_ids")
        if not isinstance(ordered_ids, list) or not all(isinstance(x, str) for x in ordered_ids):
            return Response(
                {"error": {"status": 400, "message": "Expected 'scene_ids' list of scene UUIDs."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            scenes_by_id = {str(s.id): s for s in project.storyboard_scenes.all()}
            seen = set()
            pos = 0
            to_update = []
            for sid in ordered_ids:
                if sid in scenes_by_id and sid not in seen:
                    scene = scenes_by_id[sid]
                    scene.position = pos
                    to_update.append(scene)
                    seen.add(sid)
                    pos += 1
            for sid, scene in scenes_by_id.items():
                if sid not in seen:
                    scene.position = pos
                    to_update.append(scene)
                    pos += 1
            StoryboardScene.objects.bulk_update(to_update, ["position"])

        return Response(_storyboard_payload(project))


class ProjectSceneCreateView(APIView):
    def post(self, request, pk):
        project = _get_project(pk)
        if project is None:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        data = dict(request.data)
        all_specs = {**TEMPLATE_SPECS, **THREE_TEMPLATE_SPECS}
        default_tpl = (
            "voxel_title_stage"
            if getattr(project, "render_engine", "2d") == "3d"
            else "title_animation"
        )
        template_id = data.get("template_id") or default_tpl
        data["template_id"] = template_id
        if "visual_config" not in data and template_id in all_specs:
            data["visual_config"] = copy.deepcopy(all_specs[template_id].defaults)
        if "title" not in data:
            data["title"] = f"Scene {project.storyboard_scenes.count() + 1}"
        if "transition_config" not in data:
            data["transition_config"] = {"type": "fade", "duration_seconds": 0.4}
        if "position" not in data:
            data["position"] = project.storyboard_scenes.count()

        serializer = StoryboardSceneSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        scene = serializer.save(project=project)
        reindex_project_scenes(project)
        scene.refresh_from_db()
        return Response(StoryboardSceneSerializer(scene).data, status=status.HTTP_201_CREATED)


class SceneDetailView(APIView):
    def get(self, request, pk):
        try:
            scene = StoryboardScene.objects.get(pk=pk)
        except StoryboardScene.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Scene not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(StoryboardSceneSerializer(scene).data)

    def patch(self, request, pk):
        try:
            scene = StoryboardScene.objects.get(pk=pk)
        except StoryboardScene.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Scene not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = StoryboardSceneSerializer(scene, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        return Response(StoryboardSceneSerializer(updated).data)

    def delete(self, request, pk):
        try:
            scene = StoryboardScene.objects.get(pk=pk)
        except StoryboardScene.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Scene not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        project = scene.project
        scene.delete()
        reindex_project_scenes(project)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SceneDuplicateView(APIView):
    def post(self, request, pk):
        try:
            source = StoryboardScene.objects.get(pk=pk)
        except StoryboardScene.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Scene not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        with transaction.atomic():
            # Shift later scenes down by 1
            later = list(
                StoryboardScene.objects.filter(
                    project=source.project, position__gt=source.position
                ).order_by("position")
            )
            for item in later:
                item.position += 1
            if later:
                StoryboardScene.objects.bulk_update(later, ["position"])

            clone = StoryboardScene.objects.create(
                project=source.project,
                script_section=source.script_section,
                title=f"{source.title} (Copy)",
                narration=source.narration,
                visual_objective=source.visual_objective,
                template_id=source.template_id,
                visual_config=copy.deepcopy(source.visual_config),
                transition_config=copy.deepcopy(source.transition_config),
                position=source.position + 1,
                estimated_duration_seconds=source.estimated_duration_seconds,
            )

        return Response(StoryboardSceneSerializer(clone).data, status=status.HTTP_201_CREATED)


class ProjectGenerateStoryboardView(APIView):
    def post(self, request, pk):
        project = _get_project(pk)
        if project is None:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        scene_id = request.data.get("scene_id")
        provider_id = request.data.get("provider_id")
        instructions = str(request.data.get("instructions") or "").strip()
        confirm_overwrite = bool(request.data.get("confirm_overwrite", False))

        if not scene_id and not project.script_sections.exists():
            return Response(
                {
                    "error": {
                        "status": 400,
                        "message": "Create or generate script sections before generating a storyboard.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not scene_id and project.storyboard_scenes.exists() and not confirm_overwrite:
            return Response(
                {
                    "error": {
                        "status": 409,
                        "message": "Existing scenes would be replaced. Confirm overwrite to regenerate.",
                    }
                },
                status=status.HTTP_409_CONFLICT,
            )

        target_scene = None
        if scene_id:
            try:
                target_scene = StoryboardScene.objects.get(pk=scene_id, project=project)
            except StoryboardScene.DoesNotExist:
                return Response(
                    {"error": {"status": 404, "message": "Scene not found."}},
                    status=status.HTTP_404_NOT_FOUND,
                )

        if project.jobs.filter(
            job_type=GenerationJob.JobType.STORYBOARD_GENERATION,
            status__in=[GenerationJob.Status.PENDING, GenerationJob.Status.RUNNING],
        ).exists():
            return Response(
                {
                    "error": {
                        "status": 409,
                        "message": "A storyboard generation job is already queued or running.",
                    }
                },
                status=status.HTTP_409_CONFLICT,
            )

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
                    "Active LLM provider is 'manual'. Use the Copy Prompt / Paste JSON workflow in Storyboard."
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
            scene=target_scene,
            job_type=GenerationJob.JobType.STORYBOARD_GENERATION,
            status=GenerationJob.Status.PENDING,
            progress=0,
            payload={
                "provider_id": config.provider_id,
                "model_name": config.model_name,
                "scene_id": str(target_scene.id) if target_scene else None,
                "instructions": instructions,
            },
        )
        return Response(GenerationJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)


class ProjectManualStoryboardPromptView(APIView):
    def post(self, request, pk):
        project = _get_project(pk)
        if project is None:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        scene_id = request.data.get("scene_id")
        instructions = str(request.data.get("instructions") or "").strip()
        system_prompt = build_storyboard_system_prompt(
            engine=getattr(project, "render_engine", "2d") or "2d"
        )

        if scene_id:
            try:
                target = StoryboardScene.objects.get(pk=scene_id, project=project)
            except StoryboardScene.DoesNotExist:
                return Response(
                    {"error": {"status": 404, "message": "Scene not found."}},
                    status=status.HTTP_404_NOT_FOUND,
                )
            all_scenes = list(project.storyboard_scenes.all().order_by("position", "created_at"))
            user_prompt = build_scene_regen_prompt(
                project=project,
                target_scene=target,
                all_scenes=all_scenes,
                extra_instructions=instructions,
            )
            mode = "scene"
        else:
            sections = list(project.script_sections.all().order_by("position", "created_at"))
            if not sections:
                return Response(
                    {
                        "error": {
                            "status": 400,
                            "message": "Add or generate script sections before building a storyboard prompt.",
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user_prompt = build_full_storyboard_prompt(
                project=project,
                sections=sections,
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
                "scene_id": str(scene_id) if scene_id else None,
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "combined_prompt": combined_prompt,
            }
        )


class ProjectManualStoryboardImportView(APIView):
    def post(self, request, pk):
        project = _get_project(pk)
        if project is None:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        raw_response = str(request.data.get("raw_response") or "")
        scene_id = request.data.get("scene_id")
        confirm_overwrite = bool(request.data.get("confirm_overwrite", False))

        if not raw_response.strip():
            return Response(
                {"error": {"status": 400, "message": "Paste the LLM JSON response before importing."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not scene_id and project.storyboard_scenes.exists() and not confirm_overwrite:
            return Response(
                {
                    "error": {
                        "status": 409,
                        "message": "Existing scenes would be replaced. Confirm overwrite to import.",
                    }
                },
                status=status.HTTP_409_CONFLICT,
            )

        if scene_id:
            try:
                target = StoryboardScene.objects.get(pk=scene_id, project=project)
            except StoryboardScene.DoesNotExist:
                return Response(
                    {"error": {"status": 404, "message": "Scene not found."}},
                    status=status.HTTP_404_NOT_FOUND,
                )
            try:
                parsed = validate_structured_json(raw_response, SingleSceneRegeneration)
            except Exception as exc:
                return Response(
                    {
                        "error": {
                            "status": 400,
                            "message": f"Invalid scene JSON:\n{format_validation_error(exc)}",
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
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
                target.save()
            return Response(_storyboard_payload(project))

        try:
            parsed = validate_structured_json(raw_response, GeneratedStoryboard)
        except Exception as exc:
            return Response(
                {
                    "error": {
                        "status": 400,
                        "message": f"Invalid storyboard JSON:\n{format_validation_error(exc)}",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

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

        return Response(_storyboard_payload(project))


class ProjectApproveStoryboardView(APIView):
    def post(self, request, pk):
        project = _get_project(pk)
        if project is None:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        if not project.storyboard_scenes.exists():
            return Response(
                {"error": {"status": 400, "message": "Add or generate at least one scene first."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        project.status = Project.Status.STORYBOARD_READY
        project.current_stage = Project.Stage.PREVIEW
        project.save(update_fields=["status", "current_stage", "updated_at"])
        return Response(
            {
                "project_id": str(project.id),
                "status": project.status,
                "current_stage": project.current_stage,
            }
        )
