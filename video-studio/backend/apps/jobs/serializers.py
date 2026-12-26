from rest_framework import serializers
from .models import GenerationJob


class GenerationJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = GenerationJob
        fields = [
            "id",
            "project",
            "scene",
            "job_type",
            "status",
            "progress",
            "payload",
            "result",
            "error_message",
            "attempt_count",
            "created_at",
            "started_at",
            "completed_at",
        ]
        read_only_fields = fields
