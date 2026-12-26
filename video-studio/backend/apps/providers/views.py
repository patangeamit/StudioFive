from django.db import connection, transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from core.ai import LLMConfigError, LLMError, get_llm_provider, get_llm_provider_statuses, resolve_api_key
from core.media.probe import probe_media_tools
from core.tts import build_default_tts_registry
from .models import ProviderConfiguration
from .serializers import ProviderConfigurationSerializer


def _sqlite_pragma_status() -> dict:
    if connection.vendor != "sqlite":
        return {"vendor": connection.vendor}
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA journal_mode;")
        journal_mode = cursor.fetchone()[0]
        cursor.execute("PRAGMA busy_timeout;")
        busy_timeout = cursor.fetchone()[0]
        cursor.execute("PRAGMA synchronous;")
        synchronous = cursor.fetchone()[0]
    return {
        "vendor": "sqlite",
        "journal_mode": journal_mode,
        "busy_timeout_ms": busy_timeout,
        "synchronous": synchronous,
    }


class HealthView(APIView):
    def get(self, request):
        tts_registry = build_default_tts_registry()
        return Response(
            {
                "status": "ok",
                "phase": 1,
                "database": _sqlite_pragma_status(),
                "media_tools": probe_media_tools(),
                "llm_providers": get_llm_provider_statuses(),
                "tts_providers": tts_registry.list_statuses(),
            }
        )


class ProvidersListView(APIView):
    def get(self, request):
        tts_registry = build_default_tts_registry()
        return Response(
            {
                "llm": get_llm_provider_statuses(),
                "tts": tts_registry.list_statuses(),
            }
        )


class SettingsView(APIView):
    def get(self, request):
        configs = ProviderConfiguration.objects.all()
        tts_registry = build_default_tts_registry()
        return Response(
            {
                "providers": ProviderConfigurationSerializer(configs, many=True).data,
                "runtime_status": {
                    "llm": get_llm_provider_statuses(),
                    "tts": tts_registry.list_statuses(),
                },
                "export_defaults": {
                    "width": 1920,
                    "height": 1080,
                    "fps": 60,
                    "on_screen_language": "en",
                    "narration_languages": ["hindi", "hinglish"],
                },
            }
        )

    def patch(self, request):
        updates = request.data.get("providers")
        if not isinstance(updates, list):
            return Response(
                {
                    "error": {
                        "status": 400,
                        "message": "Expected 'providers' array in request body.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        updated_objects = []
        with transaction.atomic():
            for item in updates:
                if not isinstance(item, dict):
                    return Response(
                        {"error": {"status": 400, "message": "Each provider entry must be an object."}},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                category = item.get("category")
                provider_id = item.get("provider_id")
                try:
                    config = ProviderConfiguration.objects.get(
                        category=category,
                        provider_id=provider_id,
                    )
                except ProviderConfiguration.DoesNotExist:
                    return Response(
                        {
                            "error": {
                                "status": 404,
                                "message": f"Unknown provider configuration: {category}:{provider_id}.",
                            }
                        },
                        status=status.HTTP_404_NOT_FOUND,
                    )

                serializer = ProviderConfigurationSerializer(config, data=item, partial=True)
                serializer.is_valid(raise_exception=True)
                saved = serializer.save()

                if saved.is_active:
                    ProviderConfiguration.objects.filter(category=saved.category).exclude(
                        pk=saved.pk
                    ).update(is_active=False)

                updated_objects.append(saved)

        configs = ProviderConfiguration.objects.all()
        return Response(
            {
                "providers": ProviderConfigurationSerializer(configs, many=True).data,
                "updated_count": len(updated_objects),
            }
        )


class TestLLMConnectionView(APIView):
    def post(self, request):
        provider_id = request.data.get("provider_id")
        if not provider_id:
            return Response(
                {"error": {"status": 400, "message": "provider_id is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            config = ProviderConfiguration.objects.get(
                category=ProviderConfiguration.Category.LLM,
                provider_id=provider_id,
            )
        except ProviderConfiguration.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": f"Unknown LLM provider '{provider_id}'."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        model_name = str(request.data.get("model_name") or config.model_name).strip()
        endpoint_url = str(request.data.get("endpoint_url") or config.endpoint_url).strip()

        try:
            provider = get_llm_provider(provider_id)
            result = provider.test_connection(
                model_name=model_name,
                endpoint_url=endpoint_url,
                api_key=resolve_api_key(config),
                timeout_seconds=float(config.settings.get("timeout_seconds", 25)),
            )
            return Response(result)
        except LLMConfigError as exc:
            return Response(
                {"error": {"status": 400, "message": str(exc)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except LLMError as exc:
            return Response(
                {"error": {"status": 502, "message": str(exc)}},
                status=status.HTTP_502_BAD_GATEWAY,
            )
