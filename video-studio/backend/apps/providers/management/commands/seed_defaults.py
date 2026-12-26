from django.conf import settings
from django.core.management.base import BaseCommand
from apps.providers.models import ProviderConfiguration

DEFAULT_CONFIGS = [
    {
        "category": ProviderConfiguration.Category.LLM,
        "provider_id": "gemini",
        "display_name": "Gemini API (Google Cloud)",
        "is_active": True,
        "model_name": "",
        "endpoint_url": settings.GEMINI_BASE_URL,
        "default_speaker": "",
        "api_key_env_var": "GEMINI_API_KEY",
        "settings": {"temperature": 0.4, "timeout_seconds": 90},
    },
    {
        "category": ProviderConfiguration.Category.LLM,
        "provider_id": "ollama",
        "display_name": "Ollama (Local)",
        "is_active": False,
        "model_name": "",
        "endpoint_url": settings.OLLAMA_BASE_URL,
        "default_speaker": "",
        "api_key_env_var": "",
        "settings": {"temperature": 0.4, "timeout_seconds": 120},
    },
    {
        "category": ProviderConfiguration.Category.LLM,
        "provider_id": "openai",
        "display_name": "OpenAI API (Cloud)",
        "is_active": False,
        "model_name": "",
        "endpoint_url": "https://api.openai.com/v1",
        "default_speaker": "",
        "api_key_env_var": "OPENAI_API_KEY",
        "settings": {"temperature": 0.4, "timeout_seconds": 90},
    },
    {
        "category": ProviderConfiguration.Category.LLM,
        "provider_id": "manual",
        "display_name": "Manual (Copy / Paste JSON)",
        "is_active": False,
        "model_name": "",
        "endpoint_url": "",
        "default_speaker": "",
        "api_key_env_var": "",
        "settings": {"mode": "copy_paste"},
    },
    {
        "category": ProviderConfiguration.Category.TTS,
        "provider_id": "macos_say",
        "display_name": "macOS Say (Local Testing)",
        "is_active": True,
        "model_name": "",
        "endpoint_url": "",
        "default_speaker": "Daniel",
        "api_key_env_var": "",
        "settings": {"adapter_kind": "cli_subprocess", "speed": 1.0},
    },
    {
        "category": ProviderConfiguration.Category.TTS,
        "provider_id": "kokoro_http",
        "display_name": "Kokoro (HTTP Endpoint)",
        "is_active": False,
        "model_name": "kokoro",
        "endpoint_url": "",
        "default_speaker": "af_heart",
        "api_key_env_var": "TTS_HTTP_API_KEY",
        "settings": {"adapter_kind": "http_service", "speed": 1.0, "timeout_seconds": 90},
    },
    {
        "category": ProviderConfiguration.Category.TTS,
        "provider_id": "indic_speak",
        "display_name": "Indic-Speak",
        "is_active": False,
        "model_name": "bodhan-ai/indic-speak",
        "endpoint_url": settings.INDIC_SPEAK_ENDPOINT,
        "default_speaker": "Amit",
        "api_key_env_var": "",
        "settings": {
            "adapter_kind": "http_service",
            "speed": 1.0,
            "style": "educational lecture",
            "temperature": 0.6,
            "top_p": 0.9,
            "timeout_seconds": 300,
        },
    },
    {
        "category": ProviderConfiguration.Category.TTS,
        "provider_id": "http_tts",
        "display_name": "External HTTP TTS Service",
        "is_active": False,
        "model_name": "",
        "endpoint_url": settings.TTS_HTTP_ENDPOINT,
        "default_speaker": "",
        "api_key_env_var": "TTS_HTTP_API_KEY",
        "settings": {"adapter_kind": "http_service", "speed": 1.0, "timeout_seconds": 60},
    },
    {
        "category": ProviderConfiguration.Category.TTS,
        "provider_id": "cli_tts",
        "display_name": "Local CLI TTS Engine",
        "is_active": False,
        "model_name": "",
        "endpoint_url": "",
        "default_speaker": "",
        "api_key_env_var": "",
        "settings": {"adapter_kind": "cli_subprocess", "command": "", "speed": 1.0},
    },
]


class Command(BaseCommand):
    help = "Idempotently seed default non-secret LLM and TTS provider configurations."

    def handle(self, *args, **options):
        created_count = 0
        for item in DEFAULT_CONFIGS:
            defaults = dict(item)
            if defaults["is_active"] and ProviderConfiguration.objects.filter(
                category=defaults["category"], is_active=True
            ).exists():
                defaults["is_active"] = False
            _, created = ProviderConfiguration.objects.get_or_create(
                category=item["category"],
                provider_id=item["provider_id"],
                defaults=defaults,
            )
            if created:
                created_count += 1
        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete. Created {created_count} new provider configuration(s)."
            )
        )
