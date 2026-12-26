import uuid
from django.db import models


class ProviderConfiguration(models.Model):
    """Non-secret configuration for LLM and TTS providers.

    API keys are NEVER stored in this table. Only the environment variable name
    (e.g. 'OPENAI_API_KEY') is referenced so secrets stay out of SQLite and API logs.
    """

    class Category(models.TextChoices):
        LLM = "llm", "LLM"
        TTS = "tts", "TTS"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    category = models.CharField(max_length=16, choices=Category.choices)
    provider_id = models.CharField(max_length=64)
    display_name = models.CharField(max_length=120)
    is_active = models.BooleanField(default=False)
    model_name = models.CharField(max_length=160, blank=True, default="")
    endpoint_url = models.CharField(max_length=512, blank=True, default="")
    default_speaker = models.CharField(max_length=128, blank=True, default="")
    api_key_env_var = models.CharField(max_length=128, blank=True, default="")
    settings = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category", "provider_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["category", "provider_id"],
                name="uniq_provider_category_id",
            )
        ]

    def __str__(self) -> str:
        return f"{self.category}:{self.provider_id}"
