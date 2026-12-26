import uuid
from django.db import models


class StoryboardScene(models.Model):
    class AssetStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        READY = "ready", "Ready"
        GENERATING = "generating", "Generating"
        FAILED = "failed", "Failed"
        UNAVAILABLE = "unavailable", "Unavailable"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="storyboard_scenes",
    )
    script_section = models.ForeignKey(
        "scripts.ScriptSection",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="scenes",
    )
    title = models.CharField(max_length=240)
    narration = models.TextField(blank=True, default="")
    visual_objective = models.TextField(blank=True, default="")
    template_id = models.CharField(max_length=64, default="title_animation")
    visual_config = models.JSONField(default=dict, blank=True)
    transition_config = models.JSONField(default=dict, blank=True)
    position = models.PositiveIntegerField(default=0)
    estimated_duration_seconds = models.FloatField(default=15.0)
    actual_audio_duration_seconds = models.FloatField(null=True, blank=True)
    audio_file_path = models.CharField(max_length=512, blank=True, default="")
    preview_video_path = models.CharField(max_length=512, blank=True, default="")
    video_file_path = models.CharField(max_length=512, blank=True, default="")
    audio_hash = models.CharField(max_length=64, blank=True, default="")
    video_hash = models.CharField(max_length=64, blank=True, default="")
    audio_status = models.CharField(
        max_length=24,
        choices=AssetStatus.choices,
        default=AssetStatus.PENDING,
    )
    video_status = models.CharField(
        max_length=24,
        choices=AssetStatus.choices,
        default=AssetStatus.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "created_at"]

    def __str__(self) -> str:
        return f"Scene {self.position}: {self.title}"
