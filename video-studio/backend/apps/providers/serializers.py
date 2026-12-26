import os
from rest_framework import serializers
from .models import ProviderConfiguration

FORBIDDEN_SECRET_KEYS = {"api_key", "apikey", "secret", "token", "password", "authorization"}


class ProviderConfigurationSerializer(serializers.ModelSerializer):
    api_key_configured = serializers.SerializerMethodField()

    class Meta:
        model = ProviderConfiguration
        fields = [
            "id",
            "category",
            "provider_id",
            "display_name",
            "is_active",
            "model_name",
            "endpoint_url",
            "default_speaker",
            "api_key_env_var",
            "api_key_configured",
            "settings",
            "updated_at",
        ]
        read_only_fields = ["id", "category", "provider_id", "api_key_configured", "updated_at"]

    def get_api_key_configured(self, obj: ProviderConfiguration) -> bool:
        if not obj.api_key_env_var:
            return False
        return bool(os.getenv(obj.api_key_env_var, "").strip())

    def validate_settings(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Settings must be a JSON object.")
        for key in value:
            if str(key).strip().lower() in FORBIDDEN_SECRET_KEYS:
                raise serializers.ValidationError(
                    f"Do not store secret field '{key}' in database settings. "
                    "Use an environment variable in .env instead."
                )
        return value
