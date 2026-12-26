from __future__ import annotations

import os
from typing import TypeVar
from pydantic import BaseModel
from apps.providers.models import ProviderConfiguration
from .base import LLMRequest
from .prompts import build_repair_prompt
from .providers import get_llm_provider
from .validation import (
    LLMConfigError,
    LLMResponseValidationError,
    format_validation_error,
    validate_structured_json,
)

T = TypeVar("T", bound=BaseModel)


def get_active_llm_config() -> ProviderConfiguration:
    config = ProviderConfiguration.objects.filter(
        category=ProviderConfiguration.Category.LLM,
        is_active=True,
    ).first()
    if config is None:
        raise LLMConfigError("No active LLM provider is configured. Select one in Settings.")
    return config


def resolve_api_key(config: ProviderConfiguration) -> str | None:
    if not config.api_key_env_var:
        return None
    return os.getenv(config.api_key_env_var, "").strip() or None


def generate_structured_output(
    *,
    config: ProviderConfiguration,
    system_prompt: str,
    user_prompt: str,
    schema_cls: type[T],
    max_repair_attempts: int = 2,
) -> tuple[T, dict]:
    """Generate and validate Pydantic-typed JSON output with bounded repair retries."""
    provider = get_llm_provider(config.provider_id)
    api_key = resolve_api_key(config)
    temperature = float(config.settings.get("temperature", 0.4))
    timeout_seconds = float(config.settings.get("timeout_seconds", 120))

    current_prompt = user_prompt
    last_error = ""
    attempts = 0
    total_attempts = 1 + max(0, max_repair_attempts)

    for attempt_idx in range(total_attempts):
        attempts = attempt_idx + 1
        response = provider.generate(
            LLMRequest(
                system_prompt=system_prompt,
                user_prompt=current_prompt,
                model_name=config.model_name,
                temperature=temperature if attempt_idx == 0 else min(temperature, 0.2),
                timeout_seconds=timeout_seconds,
                json_mode=True,
            ),
            endpoint_url=config.endpoint_url,
            api_key=api_key,
        )

        try:
            parsed = validate_structured_json(response.text, schema_cls)
            meta = {
                "provider_id": config.provider_id,
                "model_name": config.model_name,
                "attempts": attempts,
                "usage": response.usage,
            }
            return parsed, meta
        except Exception as exc:
            last_error = format_validation_error(exc)
            if attempt_idx + 1 < total_attempts:
                current_prompt = build_repair_prompt(
                    original_prompt=user_prompt,
                    invalid_output=response.text,
                    error_summary=last_error,
                )

    raise LLMResponseValidationError(
        f"LLM output failed schema validation after {attempts} attempt(s):\n{last_error}"
    )
