import uuid
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Project(models.Model):
    class Language(models.TextChoices):
        HINDI = "hindi", "Hindi"
        HINGLISH = "hinglish", "Hinglish"

    class TechnicalDepth(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SCRIPT_READY = "script_ready", "Script Ready"
        STORYBOARD_READY = "storyboard_ready", "Storyboard Ready"
        RENDERING = "rendering", "Rendering"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    class Stage(models.TextChoices):
        SCRIPT = "script", "Script"
        STORYBOARD = "storyboard", "Storyboard"
        PREVIEW = "preview", "Preview"
        EXPORT = "export", "Export"

    class RenderEngine(models.TextChoices):
        ENGINE_2D = "2d", "2D Manim"
        ENGINE_3D = "3d", "3D Voxel"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=240)
    description = models.TextField(blank=True, default="")
    render_engine = models.CharField(
        max_length=8,
        choices=RenderEngine.choices,
        default=RenderEngine.ENGINE_2D,
    )
    language = models.CharField(
        max_length=16,
        choices=Language.choices,
        default=Language.HINGLISH,
    )
    target_duration_seconds = models.PositiveIntegerField(
        default=300,
        validators=[MinValueValidator(30), MaxValueValidator(7200)],
    )
    audience = models.CharField(max_length=160, blank=True, default="Developers & learners")
    technical_depth = models.CharField(
        max_length=24,
        choices=TechnicalDepth.choices,
        default=TechnicalDepth.INTERMEDIATE,
    )
    theme_id = models.CharField(max_length=64, default="three_blue_one_brown_dark")
    tts_provider_id = models.CharField(max_length=64, default="indic_speak")
    speaker_id = models.CharField(max_length=128, blank=True, default="")
    additional_instructions = models.TextField(blank=True, default="")

    export_width = models.PositiveIntegerField(
        default=1920,
        validators=[MinValueValidator(320), MaxValueValidator(3840)],
    )
    export_height = models.PositiveIntegerField(
        default=1080,
        validators=[MinValueValidator(240), MaxValueValidator(2160)],
    )
    export_fps = models.PositiveIntegerField(
        default=60,
        validators=[MinValueValidator(15), MaxValueValidator(60)],
    )

    status = models.CharField(
        max_length=32,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    current_stage = models.CharField(
        max_length=24,
        choices=Stage.choices,
        default=Stage.SCRIPT,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return self.title
