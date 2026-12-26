from rest_framework import serializers
from .models import ScriptSection


class ScriptSectionSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(required=False)

    class Meta:
        model = ScriptSection
        fields = [
            "id",
            "title",
            "content",
            "key_concepts",
            "explanation_objectives",
            "position",
            "estimated_duration_seconds",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def validate_title(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Section title cannot be empty.")
        return cleaned

    def validate_estimated_duration_seconds(self, value: float) -> float:
        if value < 5 or value > 900:
            raise serializers.ValidationError("Duration must be between 5 and 900 seconds.")
        return round(float(value), 2)

    def validate_key_concepts(self, value):
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            raise serializers.ValidationError("key_concepts must be a list of strings.")
        return [x.strip() for x in value if x.strip()]

    def validate_explanation_objectives(self, value):
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            raise serializers.ValidationError("explanation_objectives must be a list of strings.")
        return [x.strip() for x in value if x.strip()]
