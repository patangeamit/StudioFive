from __future__ import annotations

import os
import shutil
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from django.conf import settings


@dataclass(frozen=True)
class LLMProviderStatus:
    provider_id: str
    display_name: str
    available: bool
    configured: bool
    message: str
    requires_api_key: bool
    api_key_env_var: str | None = None
    endpoint_url: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class LLMRequest:
    system_prompt: str
    user_prompt: str
    model_name: str
    temperature: float = 0.4
    timeout_seconds: float = 90.0
    json_mode: bool = True
    max_tokens: int | None = None


@dataclass(frozen=True)
class LLMResponse:
    text: str
    provider_id: str
    model_name: str
    usage: dict | None = None


class LLMProvider(ABC):
    """Provider-independent interface for local and cloud LLM backends."""

    provider_id: str
    display_name: str
    requires_api_key: bool = False
    api_key_env_var: str | None = None

    @abstractmethod
    def generate(
        self,
        request: LLMRequest,
        *,
        endpoint_url: str,
        api_key: str | None = None,
    ) -> LLMResponse:
        """Send a prompt and return text output."""

    @abstractmethod
    def test_connection(
        self,
        *,
        model_name: str,
        endpoint_url: str,
        api_key: str | None = None,
        timeout_seconds: float = 20.0,
    ) -> dict:
        """Perform a lightweight live request confirming connectivity and model validity."""


def get_llm_provider_statuses() -> list[dict]:
    ollama_bin = shutil.which("ollama")
    openai_key_present = bool(os.getenv(settings.OPENAI_API_KEY_ENV, "").strip())
    gemini_key_present = bool(os.getenv(settings.GEMINI_API_KEY_ENV, "").strip())

    statuses = [
        LLMProviderStatus(
            provider_id="gemini",
            display_name="Gemini API (Google Cloud)",
            available=gemini_key_present,
            configured=gemini_key_present,
            message=(
                "GEMINI_API_KEY detected in environment. Configure model name in Settings and click Test."
                if gemini_key_present
                else "Set GEMINI_API_KEY in .env to enable Gemini Developer API generation."
            ),
            requires_api_key=True,
            api_key_env_var=settings.GEMINI_API_KEY_ENV,
            endpoint_url=settings.GEMINI_BASE_URL,
        ),
        LLMProviderStatus(
            provider_id="ollama",
            display_name="Ollama (Local)",
            available=bool(ollama_bin),
            configured=True,
            message=(
                "Ollama CLI detected locally. Configure model name and endpoint in Settings."
                if ollama_bin
                else "Ollama CLI not found on PATH. Install Ollama or point endpoint to a running server."
            ),
            requires_api_key=False,
            endpoint_url=settings.OLLAMA_BASE_URL,
        ),
        LLMProviderStatus(
            provider_id="openai",
            display_name="OpenAI API (Cloud)",
            available=openai_key_present,
            configured=openai_key_present,
            message=(
                "OPENAI_API_KEY detected in environment. Configure model name in Settings and click Test."
                if openai_key_present
                else "Set OPENAI_API_KEY in .env to enable cloud script/storyboard generation."
            ),
            requires_api_key=True,
            api_key_env_var=settings.OPENAI_API_KEY_ENV,
            endpoint_url="https://api.openai.com/v1",
        ),
        LLMProviderStatus(
            provider_id="manual",
            display_name="Manual (Copy / Paste JSON)",
            available=True,
            configured=True,
            message=(
                "Zero API cost. Copy the generated system + input prompt into any LLM chat "
                "and paste the JSON response back into the editor."
            ),
            requires_api_key=False,
        ),
    ]
    return [s.to_dict() for s in statuses]
