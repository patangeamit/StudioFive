from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

TTSAdapterKind = Literal["in_process", "http_service", "cli_subprocess", "cloud_api"]


class TTSUnavailableError(RuntimeError):
    """Raised when synthesis is requested from an unconfigured or unavailable TTS engine."""


@dataclass(frozen=True)
class SpeakerOption:
    id: str
    label: str
    language: str
    description: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class ProviderStatus:
    provider_id: str
    display_name: str
    adapter_kind: TTSAdapterKind
    available: bool
    configured: bool
    message: str
    supports_languages: list[str] = field(default_factory=list)
    speakers: list[SpeakerOption] = field(default_factory=list)
    endpoint_env_var: str | None = None
    api_key_env_var: str | None = None

    def to_dict(self) -> dict:
        data = asdict(self)
        data["speakers"] = [s.to_dict() for s in self.speakers]
        return data


@dataclass(frozen=True)
class SynthesisRequest:
    text: str
    output_path: Path
    language: str
    speaker_id: str | None = None
    speed: float = 1.0
    extra_options: dict = field(default_factory=dict)


@dataclass(frozen=True)
class SynthesisResult:
    output_path: Path
    duration_seconds: float
    sample_rate: int
    provider_id: str
    speaker_id: str | None = None


class TTSProvider(ABC):
    """Provider-independent interface decoupling TTS engines from the Django backend.

    Concrete adapters may run in-process (e.g., local Indic-Speak model loaded inside
    a dedicated worker), over local HTTP (isolated venv/microservice), via a managed
    CLI subprocess (e.g., Piper, Kokoro CLI, macOS say), or via a cloud API.
    """

    provider_id: str
    display_name: str
    adapter_kind: TTSAdapterKind
    supports_languages: list[str] = ["hindi", "hinglish"]

    @abstractmethod
    def get_status(self) -> ProviderStatus:
        """Return accurate readiness/setup status without loading heavy weights."""

    @abstractmethod
    def list_speakers(self) -> list[SpeakerOption]:
        """Return speakers exposed by this provider."""

    def load(self) -> None:
        """Optional hook to warm up or connect to a persistent model/service."""

    def unload(self) -> None:
        """Optional hook to release model memory or close network handles."""

    @abstractmethod
    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        """Generate a WAV file at request.output_path and return verified metadata."""


class TTSProviderRegistry:
    """Authoritative registry of configured TTS adapters."""

    def __init__(self) -> None:
        self._providers: dict[str, TTSProvider] = {}

    def register(self, provider: TTSProvider) -> None:
        self._providers[provider.provider_id] = provider

    def get(self, provider_id: str) -> TTSProvider:
        if provider_id not in self._providers:
            raise KeyError(f"Unknown TTS provider: {provider_id}")
        return self._providers[provider_id]

    def list_providers(self) -> list[TTSProvider]:
        return list(self._providers.values())

    def list_statuses(self) -> list[dict]:
        return [provider.get_status().to_dict() for provider in self._providers.values()]
