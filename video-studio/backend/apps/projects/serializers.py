from rest_framework import serializers
from core.manim_engine.themes.registry import THEME_REGISTRY
from core.three_engine.themes import THREE_THEME_REGISTRY
from core.tts import build_default_tts_registry
from .models import Project


class ProjectSerializer(serializers.ModelSerializer):
    script_section_count = serializers.SerializerMethodField()
    scene_count = serializers.SerializerMethodField()
    active_job_count = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            "id",
            "title",
            "description",
            "render_engine",
            "language",
            "target_duration_seconds",
            "audience",
            "technical_depth",
            "theme_id",
            "tts_provider_id",
            "speaker_id",
            "additional_instructions",
            "export_width",
            "export_height",
            "export_fps",
            "status",
            "current_stage",
            "script_section_count",
            "scene_count",
            "active_job_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "script_section_count",
            "scene_count",
            "active_job_count",
            "created_at",
            "updated_at",
        ]

    def validate_title(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Project title cannot be empty.")
        return cleaned

    def validate_theme_id(self, value: str) -> str:
        if value not in THEME_REGISTRY and value not in THREE_THEME_REGISTRY:
            allowed = list(THEME_REGISTRY.keys()) + list(THREE_THEME_REGISTRY.keys())
            raise serializers.ValidationError(
                f"Unknown theme '{value}'. Choose one of: {', '.join(allowed)}."
            )
        return value

    def validate_tts_provider_id(self, value: str) -> str:
        allowed = {p.provider_id for p in build_default_tts_registry().list_providers()}
        if value not in allowed:
            raise serializers.ValidationError(
                f"Unknown TTS provider '{value}'. Choose one of: {', '.join(sorted(allowed))}."
            )
        return value

    def get_script_section_count(self, obj: Project) -> int:
        if hasattr(obj, "annotated_script_count"):
            return obj.annotated_script_count
        return obj.script_sections.count()

    def get_scene_count(self, obj: Project) -> int:
        if hasattr(obj, "annotated_scene_count"):
            return obj.annotated_scene_count
        return obj.storyboard_scenes.count()

    def get_active_job_count(self, obj: Project) -> int:
        if hasattr(obj, "annotated_active_job_count"):
            return obj.annotated_active_job_count
        return obj.jobs.filter(status__in=["pending", "running"]).count()
