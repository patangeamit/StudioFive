import uuid
from django.db import models


class ScriptSection(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="script_sections",
    )
    title = models.CharField(max_length=240)
    content = models.TextField(blank=True, default="")
    key_concepts = models.JSONField(default=list, blank=True)
    explanation_objectives = models.JSONField(default=list, blank=True)
    position = models.PositiveIntegerField(default=0)
    estimated_duration_seconds = models.FloatField(default=30.0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "created_at"]

    def __str__(self) -> str:
        return f"{self.position}. {self.title}"
