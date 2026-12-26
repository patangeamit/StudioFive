import uuid
from django.db import models


class GenerationJob(models.Model):
    class JobType(models.TextChoices):
        SCRIPT_GENERATION = "script_generation", "Script Generation"
        STORYBOARD_GENERATION = "storyboard_generation", "Storyboard Generation"
        AUDIO_GENERATION = "audio_generation", "Audio Generation"
        SCENE_PREVIEW = "scene_preview", "Scene Preview"
        SCENE_RENDER = "scene_render", "Scene Render"
        FINAL_EXPORT = "final_export", "Final Export"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="jobs",
    )
    scene = models.ForeignKey(
        "storyboards.StoryboardScene",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="jobs",
    )
    job_type = models.CharField(max_length=32, choices=JobType.choices)
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.PENDING,
    )
    progress = models.PositiveSmallIntegerField(default=0)
    payload = models.JSONField(default=dict, blank=True)
    result = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True, default="")
    attempt_count = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"], name="idx_job_status_created"),
            models.Index(fields=["project", "status"], name="idx_job_project_status"),
        ]

    def __str__(self) -> str:
        return f"{self.job_type} ({self.status})"
