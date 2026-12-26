from __future__ import annotations

import base64
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
import httpx
from django.conf import settings
from core.media.audio import transcode_to_canonical_wav
from .base import (
    ProviderStatus,
    SpeakerOption,
    SynthesisRequest,
    SynthesisResult,
    TTSProvider,
    TTSProviderRegistry,
    TTSUnavailableError,
)

_SAY_VOICE_LINE_RE = re.compile(r"^(.+?)\s{2,}([a-z]{2}_[A-Z]{2})\s+#\s*(.*)$")
_INDICSPEAK_VOICES_CACHE: dict[str, tuple[float, list[SpeakerOption]]] = {}
_KOKORO_VOICES_CACHE: dict[str, tuple[float, list[SpeakerOption]]] = {}


def _get_tts_db_config(provider_id: str):
    """Safely look up non-secret ProviderConfiguration without hard coupling."""
    try:
        from apps.providers.models import ProviderConfiguration

        return ProviderConfiguration.objects.filter(
            category=ProviderConfiguration.Category.TTS,
            provider_id=provider_id,
        ).first()
    except Exception:
        return None


class MacOSSayAdapter(TTSProvider):
    """Built-in macOS `say` CLI adapter (great for instant local end-to-end testing)."""

    provider_id = "macos_say"
    display_name = "macOS Say (Local Testing)"
    adapter_kind = "cli_subprocess"
    supports_languages = ["hinglish", "hindi"]

    def _say_path(self) -> str | None:
        return shutil.which("say")

    def list_speakers(self) -> list[SpeakerOption]:
        say_bin = self._say_path()
        if not say_bin:
            return []
        try:
            completed = subprocess.run(
                [say_bin, "-v", "?"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return []

        preferred_locales = {"en_IN", "hi_IN", "en_US", "en_GB"}
        preferred: list[SpeakerOption] = []
        others: list[SpeakerOption] = []
        for line in (completed.stdout or "").splitlines():
            m = _SAY_VOICE_LINE_RE.match(line.strip())
            if not m:
                continue
            voice_name, locale, sample = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
            option = SpeakerOption(
                id=voice_name,
                label=f"{voice_name} ({locale})",
                language=locale,
                description=sample[:60],
            )
            if locale in preferred_locales:
                preferred.append(option)
            else:
                others.append(option)
        return (preferred + others)[:60]

    def get_status(self) -> ProviderStatus:
        say_bin = self._say_path()
        ffmpeg_ok = bool(shutil.which("ffmpeg")) and bool(shutil.which("ffprobe"))
        available = bool(say_bin) and ffmpeg_ok
        speakers = self.list_speakers() if available else []
        if not say_bin:
            msg = "macOS `say` command not found on this system."
        elif not ffmpeg_ok:
            msg = "ffmpeg and ffprobe are required to convert `say` output to canonical WAV."
        else:
            msg = f"Ready locally with {len(speakers)} voice(s). Outputs canonical 24kHz mono WAV."
        return ProviderStatus(
            provider_id=self.provider_id,
            display_name=self.display_name,
            adapter_kind=self.adapter_kind,
            available=available,
            configured=available,
            message=msg,
            supports_languages=self.supports_languages,
            speakers=speakers,
        )

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        say_bin = self._say_path()
        if not say_bin:
            raise TTSUnavailableError("macOS `say` command is not available.")
        if not request.text.strip():
            raise ValueError("Cannot synthesize empty narration text.")

        speed = max(0.5, min(2.0, float(request.speed or 1.0)))
        rate_wpm = int(round(175 * speed))

        with tempfile.TemporaryDirectory(prefix="studio_say_") as tmp_dir:
            aiff_path = Path(tmp_dir) / "speech.aiff"
            cmd = [say_bin, "-o", str(aiff_path), "-r", str(rate_wpm)]
            if request.speaker_id:
                cmd.extend(["-v", request.speaker_id.strip()])
            cmd.append(request.text)

            completed = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
            if completed.returncode != 0:
                raise RuntimeError(
                    f"macOS say failed (voice='{request.speaker_id or 'default'}'): "
                    f"{completed.stderr.strip()}"
                )
            if not aiff_path.exists() or aiff_path.stat().st_size == 0:
                raise RuntimeError("macOS say finished without generating audio.")

            probe = transcode_to_canonical_wav(aiff_path, Path(request.output_path))

        return SynthesisResult(
            output_path=Path(request.output_path),
            duration_seconds=probe.duration_seconds,
            sample_rate=probe.sample_rate,
            provider_id=self.provider_id,
            speaker_id=request.speaker_id,
        )


class KokoroHttpAdapter(TTSProvider):
    """Decoupled Kokoro / OpenAI-compatible HTTP speech synthesis adapter."""

    provider_id = "kokoro_http"
    display_name = "Kokoro (HTTP Endpoint)"
    adapter_kind = "http_service"
    supports_languages = ["hinglish", "hindi"]

    def _endpoint(self) -> str:
        cfg = _get_tts_db_config(self.provider_id)
        db_ep = (cfg.endpoint_url or "").strip() if cfg else ""
        env_ep = os.getenv("KOKORO_TTS_ENDPOINT", os.getenv("TTS_HTTP_ENDPOINT", "")).strip()
        return db_ep or env_ep

    def _model_name(self) -> str:
        cfg = _get_tts_db_config(self.provider_id)
        return (cfg.model_name or "").strip() if cfg else "kokoro"

    def get_status(self) -> ProviderStatus:
        endpoint = self._endpoint()
        ffmpeg_ok = bool(shutil.which("ffmpeg")) and bool(shutil.which("ffprobe"))
        configured = bool(endpoint)
        available = configured and ffmpeg_ok
        speakers = self.list_speakers() if available else []
        if not configured:
            msg = "Set the Kokoro endpoint URL in Settings or KOKORO_TTS_ENDPOINT in .env."
        elif not ffmpeg_ok:
            msg = "ffmpeg and ffprobe are required to normalize Kokoro audio."
        else:
            msg = f"Endpoint configured ({endpoint}). Sends OpenAI-compatible POST /v1/audio/speech."
        return ProviderStatus(
            provider_id=self.provider_id,
            display_name=self.display_name,
            adapter_kind=self.adapter_kind,
            available=available,
            configured=configured,
            message=msg,
            supports_languages=self.supports_languages,
            speakers=speakers,
            endpoint_env_var="KOKORO_TTS_ENDPOINT",
            api_key_env_var="TTS_HTTP_API_KEY",
        )

    def list_speakers(self) -> list[SpeakerOption]:
        fallback = [
            SpeakerOption("hf_alpha", "hf_alpha (Hindi Female)", "hi"),
            SpeakerOption("hf_beta", "hf_beta (Hindi Female)", "hi"),
            SpeakerOption("hm_omega", "hm_omega (Hindi Male)", "hi"),
            SpeakerOption("hm_psi", "hm_psi (Hindi Male)", "hi"),
            SpeakerOption("af_heart", "af_heart (US English Female)", "en-US"),
            SpeakerOption("am_michael", "am_michael (US English Male)", "en-US"),
            SpeakerOption("am_adam", "am_adam (US English Male)", "en-US"),
            SpeakerOption("bf_emma", "bf_emma (UK English Female)", "en-GB"),
            SpeakerOption("bm_daniel", "bm_daniel (UK English Male)", "en-GB"),
        ]
        endpoint = self._endpoint()
        if not endpoint:
            return fallback
        now = time.monotonic()
        cached = _KOKORO_VOICES_CACHE.get(endpoint)
        if cached and now - cached[0] < 60.0:
            return cached[1]
        base = endpoint.rstrip("/").removesuffix("/audio/speech").removesuffix("/v1")
        try:
            with httpx.Client(timeout=2.0) as client:
                resp = client.get(f"{base}/v1/audio/voices")
            if resp.status_code == 200:
                raw = resp.json().get("voices") or []
                voices = [
                    SpeakerOption(
                        id=str(v["id"]),
                        label=str(v.get("label") or v["id"]),
                        language=str(v.get("language") or "en"),
                        description=str(v.get("description") or ""),
                    )
                    for v in raw
                ]
                if voices:
                    _KOKORO_VOICES_CACHE[endpoint] = (now, voices)
                    return voices
        except httpx.HTTPError:
            pass
        return fallback

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        endpoint = self._endpoint()
        if not endpoint:
            raise TTSUnavailableError(self.get_status().message)

        clean_base = endpoint.rstrip("/")
        if clean_base.endswith("/audio/speech"):
            url = clean_base
        elif clean_base.endswith("/v1"):
            url = f"{clean_base}/audio/speech"
        else:
            url = f"{clean_base}/v1/audio/speech"

        api_key = os.getenv(settings.TTS_HTTP_API_KEY_ENV, "").strip()
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload = {
            "model": self._model_name() or "kokoro",
            "input": request.text,
            "voice": (request.speaker_id or "af_heart").strip(),
            "response_format": "wav",
            "speed": max(0.5, min(2.0, float(request.speed or 1.0))),
        }

        try:
            with httpx.Client(timeout=float(request.extra_options.get("timeout_seconds", 90))) as client:
                resp = client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Kokoro TTS request failed ({url}): {exc}") from exc

        if resp.status_code >= 400:
            raise RuntimeError(
                f"Kokoro TTS returned HTTP {resp.status_code}: {resp.text[:300]}"
            )

        with tempfile.TemporaryDirectory(prefix="studio_kokoro_") as tmp_dir:
            raw_path = Path(tmp_dir) / "raw_audio.bin"
            raw_path.write_bytes(resp.content)
            probe = transcode_to_canonical_wav(raw_path, Path(request.output_path))

        return SynthesisResult(
            output_path=Path(request.output_path),
            duration_seconds=probe.duration_seconds,
            sample_rate=probe.sample_rate,
            provider_id=self.provider_id,
            speaker_id=request.speaker_id,
        )


class HttpTTSServiceAdapter(TTSProvider):
    """Generic decoupled HTTP TTS microservice adapter.

    POSTs `{text, language, speaker_id, speed}` to the configured endpoint and accepts
    either raw audio bytes or JSON containing `audio_base64`.
    """

    provider_id = "http_tts"
    display_name = "External HTTP TTS Service"
    adapter_kind = "http_service"
    supports_languages = ["hindi", "hinglish"]

    def _endpoint(self) -> str:
        cfg = _get_tts_db_config(self.provider_id)
        db_ep = (cfg.endpoint_url or "").strip() if cfg else ""
        env_ep = os.getenv("TTS_HTTP_ENDPOINT", settings.TTS_HTTP_ENDPOINT).strip()
        return db_ep or env_ep

    def get_status(self) -> ProviderStatus:
        endpoint = self._endpoint()
        configured = bool(endpoint)
        ffmpeg_ok = bool(shutil.which("ffmpeg")) and bool(shutil.which("ffprobe"))
        available = configured and ffmpeg_ok
        msg = (
            f"Endpoint configured ({endpoint})."
            if available
            else "Set endpoint URL in Settings or TTS_HTTP_ENDPOINT in .env to connect any external TTS service."
        )
        return ProviderStatus(
            provider_id=self.provider_id,
            display_name=self.display_name,
            adapter_kind=self.adapter_kind,
            available=available,
            configured=configured,
            message=msg,
            supports_languages=self.supports_languages,
            endpoint_env_var="TTS_HTTP_ENDPOINT",
            api_key_env_var="TTS_HTTP_API_KEY",
        )

    def list_speakers(self) -> list[SpeakerOption]:
        return []

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        endpoint = self._endpoint()
        if not endpoint:
            raise TTSUnavailableError(self.get_status().message)

        api_key = os.getenv(settings.TTS_HTTP_API_KEY_ENV, "").strip()
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload = {
            "text": request.text,
            "language": request.language,
            "speaker_id": request.speaker_id or "",
            "speed": max(0.5, min(2.0, float(request.speed or 1.0))),
        }

        try:
            with httpx.Client(timeout=float(request.extra_options.get("timeout_seconds", 120))) as client:
                resp = client.post(endpoint, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise RuntimeError(f"HTTP TTS request failed ({endpoint}): {exc}") from exc

        if resp.status_code >= 400:
            raise RuntimeError(f"HTTP TTS returned HTTP {resp.status_code}: {resp.text[:300]}")

        content_type = (resp.headers.get("content-type") or "").lower()
        if "application/json" in content_type:
            data = resp.json()
            encoded = data.get("audio_base64")
            if not encoded:
                raise RuntimeError("HTTP TTS JSON response missing 'audio_base64' field.")
            audio_bytes = base64.b64decode(encoded)
        else:
            audio_bytes = resp.content

        with tempfile.TemporaryDirectory(prefix="studio_httptts_") as tmp_dir:
            raw_path = Path(tmp_dir) / "raw_audio.bin"
            raw_path.write_bytes(audio_bytes)
            probe = transcode_to_canonical_wav(raw_path, Path(request.output_path))

        return SynthesisResult(
            output_path=Path(request.output_path),
            duration_seconds=probe.duration_seconds,
            sample_rate=probe.sample_rate,
            provider_id=self.provider_id,
            speaker_id=request.speaker_id,
        )


class IndicSpeakAdapter(TTSProvider):
    """Decoupled HTTP client for the local Indic-Speak Hinglish/Hindi TTS server.

    Connects to `services/indicspeak-tts/server.py` (default http://127.0.0.1:8890)
    which lazy-loads the 6.6 GB model on first request, auto-unloads after idle timeout,
    and exposes live `/health` model-load cues plus `POST /unload`.
    """

    provider_id = "indic_speak"
    display_name = "Indic-Speak"
    adapter_kind = "http_service"
    supports_languages = ["hindi", "hinglish"]

    def _endpoint(self) -> str:
        cfg = _get_tts_db_config(self.provider_id)
        db_ep = (cfg.endpoint_url or "").strip() if cfg else ""
        env_ep = os.getenv("INDIC_SPEAK_ENDPOINT", settings.INDIC_SPEAK_ENDPOINT).strip()
        return db_ep or env_ep

    def _settings(self) -> dict:
        cfg = _get_tts_db_config(self.provider_id)
        return dict(cfg.settings or {}) if cfg else {}

    def get_runtime_status(self) -> dict:
        endpoint = self._endpoint()
        if not endpoint:
            return {
                "reachable": False,
                "model_state": "unconfigured",
                "model_loaded": False,
                "idle_seconds_remaining": None,
                "idle_timeout_seconds": None,
                "device": None,
                "last_error": None,
            }
        url = f"{endpoint.rstrip('/')}/health"
        try:
            with httpx.Client(timeout=3.0) as client:
                resp = client.get(url)
            if resp.status_code >= 400:
                return {
                    "reachable": False,
                    "model_state": "error",
                    "model_loaded": False,
                    "idle_seconds_remaining": None,
                    "idle_timeout_seconds": None,
                    "device": None,
                    "last_error": f"HTTP {resp.status_code}",
                }
            data = resp.json()
            return {
                "reachable": True,
                "model_state": data.get("model_state", "unknown"),
                "model_loaded": bool(data.get("model_loaded", False)),
                "idle_seconds_remaining": data.get("idle_seconds_remaining"),
                "idle_timeout_seconds": data.get("idle_timeout_seconds"),
                "device": data.get("device"),
                "dtype": data.get("dtype"),
                "last_error": data.get("last_error"),
            }
        except httpx.HTTPError as exc:
            return {
                "reachable": False,
                "model_state": "offline",
                "model_loaded": False,
                "idle_seconds_remaining": None,
                "idle_timeout_seconds": None,
                "device": None,
                "last_error": str(exc),
            }

    def unload_model(self) -> dict:
        endpoint = self._endpoint()
        if not endpoint:
            raise TTSUnavailableError("Indic-Speak endpoint is not configured.")
        url = f"{endpoint.rstrip('/')}/unload"
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(url)
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Failed to contact Indic-Speak server ({url}): {exc}") from exc
        if resp.status_code >= 400:
            raise RuntimeError(f"Indic-Speak /unload returned HTTP {resp.status_code}: {resp.text[:200]}")
        return resp.json()

    def get_status(self) -> ProviderStatus:
        endpoint = self._endpoint()
        ffmpeg_ok = bool(shutil.which("ffmpeg")) and bool(shutil.which("ffprobe"))
        configured = bool(endpoint)
        available = configured and ffmpeg_ok
        if not configured:
            msg = (
                "Set INDIC_SPEAK_ENDPOINT or Service Endpoint in Settings "
                "(default local server: http://127.0.0.1:8890)."
            )
            speakers: list[SpeakerOption] = []
        elif not ffmpeg_ok:
            msg = "ffmpeg and ffprobe are required to normalize Indic-Speak audio."
            speakers = []
        else:
            msg = f"Endpoint configured ({endpoint}). Lazy-loads 6.6 GB model on first synthesis."
            speakers = self.list_speakers()

        return ProviderStatus(
            provider_id=self.provider_id,
            display_name=self.display_name,
            adapter_kind="http_service",
            available=available,
            configured=configured,
            message=msg,
            supports_languages=self.supports_languages,
            speakers=speakers,
            endpoint_env_var="INDIC_SPEAK_ENDPOINT",
        )

    def list_speakers(self) -> list[SpeakerOption]:
        fallback = [
            SpeakerOption("Amit", "Amit (Hindi Male — Lectures)", "hi-en", "Balanced e-learning voice."),
            SpeakerOption("Kavya", "Kavya (Hindi Female — Clear)", "hi-en", "Composed clear voice."),
            SpeakerOption("Chinmay", "Chinmay (Marathi Male — Warm)", "mr-en", "Cross-lingual teacher voice."),
            SpeakerOption("Anagha", "Anagha (Marathi Female — Host)", "mr-en", "Cross-lingual broadcast voice."),
        ]
        endpoint = self._endpoint()
        if not endpoint:
            return []
        now = time.monotonic()
        cached = _INDICSPEAK_VOICES_CACHE.get(endpoint)
        if cached and now - cached[0] < 60.0:
            return cached[1]
        try:
            with httpx.Client(timeout=2.0) as client:
                resp = client.get(f"{endpoint.rstrip('/')}/voices")
            if resp.status_code == 200:
                raw = resp.json().get("voices") or []
                voices = [
                    SpeakerOption(
                        id=str(v["id"]),
                        label=str(v.get("label") or v["id"]),
                        language=str(v.get("language") or "hi-en"),
                        description=str(v.get("description") or ""),
                    )
                    for v in raw
                ]
                _INDICSPEAK_VOICES_CACHE[endpoint] = (now, voices)
                return voices
        except httpx.HTTPError:
            pass
        return fallback

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        endpoint = self._endpoint()
        if not endpoint:
            raise TTSUnavailableError(self.get_status().message)

        cfg_settings = self._settings()
        base = endpoint.rstrip("/")
        url = base if base.endswith("/synthesize") else f"{base}/synthesize"

        payload = {
            "text": request.text,
            "speaker": (request.speaker_id or "Amit").strip(),
            "style": str(request.extra_options.get("style") or cfg_settings.get("style") or ""),
            "temperature": float(request.extra_options.get("temperature", cfg_settings.get("temperature", 0.6))),
            "top_p": float(request.extra_options.get("top_p", cfg_settings.get("top_p", 0.9))),
            "speed": max(0.5, min(2.0, float(request.speed or 1.0))),
            "language": request.language,
        }

        try:
            # Long timeout because first request lazy-loads the 6.6 GB model on MPS
            with httpx.Client(timeout=float(cfg_settings.get("timeout_seconds", 300))) as client:
                resp = client.post(url, json=payload)
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Indic-Speak request failed ({url}): {exc}") from exc

        if resp.status_code >= 400:
            raise RuntimeError(
                f"Indic-Speak returned HTTP {resp.status_code}: {resp.text[:400]}"
            )

        with tempfile.TemporaryDirectory(prefix="studio_indicspeak_") as tmp_dir:
            raw_path = Path(tmp_dir) / "raw.wav"
            raw_path.write_bytes(resp.content)
            probe = transcode_to_canonical_wav(raw_path, Path(request.output_path))

        return SynthesisResult(
            output_path=Path(request.output_path),
            duration_seconds=probe.duration_seconds,
            sample_rate=probe.sample_rate,
            provider_id=self.provider_id,
            speaker_id=request.speaker_id or "Amit",
        )


class SubprocessCLITTSAdapter(TTSProvider):
    """Boundary adapter for future local CLI TTS engines (e.g., Piper, Kokoro CLI)."""

    provider_id = "cli_tts"
    display_name = "Local CLI TTS Engine"
    adapter_kind = "cli_subprocess"
    supports_languages = ["hindi", "hinglish"]

    def get_status(self) -> ProviderStatus:
        return ProviderStatus(
            provider_id=self.provider_id,
            display_name=self.display_name,
            adapter_kind=self.adapter_kind,
            available=False,
            configured=False,
            message=(
                "Generic CLI TTS adapter placeholder. Use macOS Say for local testing or configure "
                "a Kokoro / HTTP TTS endpoint."
            ),
            supports_languages=self.supports_languages,
        )

    def list_speakers(self) -> list[SpeakerOption]:
        return []

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        raise TTSUnavailableError(self.get_status().message)


def build_default_tts_registry() -> TTSProviderRegistry:
    registry = TTSProviderRegistry()
    registry.register(MacOSSayAdapter())
    registry.register(KokoroHttpAdapter())
    registry.register(IndicSpeakAdapter())
    registry.register(HttpTTSServiceAdapter())
    registry.register(SubprocessCLITTSAdapter())
    return registry
