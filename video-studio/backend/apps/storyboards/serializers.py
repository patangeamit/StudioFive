from rest_framework import serializers
from core.manim_engine.registry import TEMPLATE_SPECS
from core.manim_engine.schemas import assert_no_devanagari, validate_template_params
from core.three_engine.registry import THREE_TEMPLATE_SPECS
from .models import StoryboardScene


def _all_template_specs():
    return {**TEMPLATE_SPECS, **THREE_TEMPLATE_SPECS}


class StoryboardSceneSerializer(serializers.ModelSerializer):
    class Meta:
        model = StoryboardScene
        fields = [
            "id",
            "project",
            "script_section",
            "title",
            "narration",
            "visual_objective",
            "template_id",
            "visual_config",
            "transition_config",
            "position",
            "estimated_duration_seconds",
            "actual_audio_duration_seconds",
            "audio_file_path",
            "preview_video_path",
            "video_file_path",
            "audio_status",
            "video_status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "project",
            "actual_audio_duration_seconds",
            "audio_file_path",
            "preview_video_path",
            "video_file_path",
            "audio_status",
            "video_status",
            "created_at",
            "updated_at",
        ]

    def validate_title(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Scene title cannot be empty.")
        try:
            return assert_no_devanagari(cleaned, "title")
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_visual_objective(self, value: str) -> str:
        cleaned = value.strip()
        try:
            return assert_no_devanagari(cleaned, "visual_objective")
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_template_id(self, value: str) -> str:
        specs = _all_template_specs()
        if value not in specs:
            raise serializers.ValidationError(
                f"Unknown template '{value}'. Allowed: {', '.join(sorted(specs.keys()))}."
            )
        return value

    def validate_estimated_duration_seconds(self, value: float) -> float:
        if value < 3.0 or value > 180.0:
            raise serializers.ValidationError("Scene duration must be between 3 and 180 seconds.")
        return round(float(value), 2)

    def validate_transition_config(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("transition_config must be an object.")
        ttype = value.get("type", "fade")
        if ttype not in {"fade", "cut", "slide"}:
            raise serializers.ValidationError("transition_config.type must be fade, cut, or slide.")
        dur = float(value.get("duration_seconds", 0.4))
        if dur < 0.0 or dur > 3.0:
            raise serializers.ValidationError("transition_config.duration_seconds must be 0–3s.")
        return {"type": ttype, "duration_seconds": round(dur, 2)}

    def validate(self, attrs):
        specs = _all_template_specs()
        instance = self.instance
        template_id = attrs.get(
            "template_id", instance.template_id if instance else "title_animation"
        )
        visual_config = attrs.get(
            "visual_config", instance.visual_config if instance else None
        )
        if visual_config is None:
            visual_config = dict(specs[template_id].defaults)

        # If template changed without sending visual_config, load safe defaults for new template
        if (
            instance is not None
            and "template_id" in attrs
            and attrs["template_id"] != instance.template_id
            and "visual_config" not in attrs
        ):
            visual_config = dict(specs[template_id].defaults)

        try:
            attrs["visual_config"] = validate_template_params(template_id, visual_config)
        except ValueError as exc:
            raise serializers.ValidationError({"visual_config": str(exc)}) from exc

        return attrs
