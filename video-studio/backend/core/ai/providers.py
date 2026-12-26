from __future__ import annotations

import httpx
from .base import LLMProvider, LLMRequest, LLMResponse
from .validation import LLMConfigError, LLMError


def _extract_http_error(resp: httpx.Response) -> str:
    try:
        body = resp.json()
        if isinstance(body, dict):
            err = body.get("error")
            if isinstance(err, dict) and err.get("message"):
                return f"HTTP {resp.status_code}: {err['message']}"
            if isinstance(err, str):
                return f"HTTP {resp.status_code}: {err}"
    except ValueError:
        pass
    snippet = (resp.text or "").strip()[:300]
    return f"HTTP {resp.status_code}: {snippet or resp.reason_phrase}"


class GeminiProvider(LLMProvider):
    """Google Gemini Developer API provider using x-goog-api-key header."""

    provider_id = "gemini"
    display_name = "Gemini API (Google Cloud)"
    requires_api_key = True
    api_key_env_var = "GEMINI_API_KEY"

    def _endpoint(self, base_url: str, model_name: str) -> str:
        clean_base = (base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        clean_model = model_name.strip().removeprefix("models/")
        if not clean_model:
            raise LLMConfigError("Gemini model name is required. Set it in Settings.")
        return f"{clean_base}/models/{clean_model}:generateContent"

    def generate(
        self,
        request: LLMRequest,
        *,
        endpoint_url: str,
        api_key: str | None = None,
    ) -> LLMResponse:
        if not api_key or not api_key.strip():
            raise LLMConfigError(
                "GEMINI_API_KEY is missing. Add it to video-studio/.env and restart the backend/worker."
            )
        url = self._endpoint(endpoint_url, request.model_name)

        generation_config: dict = {"temperature": request.temperature}
        if request.json_mode:
            generation_config["responseMimeType"] = "application/json"
        if request.max_tokens:
            generation_config["maxOutputTokens"] = request.max_tokens

        payload: dict = {
            "contents": [{"role": "user", "parts": [{"text": request.user_prompt}]}],
            "generationConfig": generation_config,
        }
        if request.system_prompt.strip():
            payload["system_instruction"] = {
                "parts": [{"text": request.system_prompt}],
            }

        try:
            with httpx.Client(timeout=request.timeout_seconds) as client:
                resp = client.post(
                    url,
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": api_key.strip(),
                    },
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise LLMError(f"Gemini request failed: {exc}") from exc

        if resp.status_code >= 400:
            raise LLMError(f"Gemini API error — {_extract_http_error(resp)}")

        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            block_reason = data.get("promptFeedback", {}).get("blockReason")
            raise LLMError(
                f"Gemini returned no candidates.{f' Reason: {block_reason}' if block_reason else ''}"
            )

        parts = candidates[0].get("content", {}).get("parts") or []
        text_chunks = [
            part["text"]
            for part in parts
            if isinstance(part, dict) and isinstance(part.get("text"), str) and not part.get("thought")
        ]
        output_text = "\n".join(text_chunks).strip()
        if not output_text:
            raise LLMError("Gemini returned an empty response body.")

        return LLMResponse(
            text=output_text,
            provider_id=self.provider_id,
            model_name=request.model_name,
            usage=data.get("usageMetadata"),
        )

    def test_connection(
        self,
        *,
        model_name: str,
        endpoint_url: str,
        api_key: str | None = None,
        timeout_seconds: float = 20.0,
    ) -> dict:
        resp = self.generate(
            LLMRequest(
                system_prompt="Reply strictly with valid JSON.",
                user_prompt='Return {"ok": true}',
                model_name=model_name,
                temperature=0.0,
                timeout_seconds=timeout_seconds,
                json_mode=True,
                max_tokens=64,
            ),
            endpoint_url=endpoint_url,
            api_key=api_key,
        )
        return {"ok": True, "provider_id": self.provider_id, "model_name": model_name, "reply": resp.text}


class OpenAIProvider(LLMProvider):
    """OpenAI Chat Completions compatible cloud provider."""

    provider_id = "openai"
    display_name = "OpenAI API (Cloud)"
    requires_api_key = True
    api_key_env_var = "OPENAI_API_KEY"

    def generate(
        self,
        request: LLMRequest,
        *,
        endpoint_url: str,
        api_key: str | None = None,
    ) -> LLMResponse:
        if not api_key or not api_key.strip():
            raise LLMConfigError(
                "OPENAI_API_KEY is missing. Add it to video-studio/.env and restart the backend/worker."
            )
        if not request.model_name.strip():
            raise LLMConfigError("OpenAI model name is required. Set it in Settings.")

        url = f"{(endpoint_url or 'https://api.openai.com/v1').rstrip('/')}/chat/completions"
        messages = []
        if request.system_prompt.strip():
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.user_prompt})

        payload: dict = {
            "model": request.model_name.strip(),
            "messages": messages,
            "temperature": request.temperature,
        }
        if request.json_mode:
            payload["response_format"] = {"type": "json_object"}
        if request.max_tokens:
            payload["max_tokens"] = request.max_tokens

        try:
            with httpx.Client(timeout=request.timeout_seconds) as client:
                resp = client.post(
                    url,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {api_key.strip()}",
                    },
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise LLMError(f"OpenAI request failed: {exc}") from exc

        if resp.status_code >= 400:
            raise LLMError(f"OpenAI API error — {_extract_http_error(resp)}")

        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise LLMError("OpenAI returned no choices.")
        output_text = (choices[0].get("message", {}).get("content") or "").strip()
        if not output_text:
            raise LLMError("OpenAI returned an empty message.")

        return LLMResponse(
            text=output_text,
            provider_id=self.provider_id,
            model_name=request.model_name,
            usage=data.get("usage"),
        )

    def test_connection(
        self,
        *,
        model_name: str,
        endpoint_url: str,
        api_key: str | None = None,
        timeout_seconds: float = 20.0,
    ) -> dict:
        resp = self.generate(
            LLMRequest(
                system_prompt="Reply strictly with valid JSON.",
                user_prompt='Return {"ok": true}',
                model_name=model_name,
                temperature=0.0,
                timeout_seconds=timeout_seconds,
                json_mode=True,
                max_tokens=64,
            ),
            endpoint_url=endpoint_url,
            api_key=api_key,
        )
        return {"ok": True, "provider_id": self.provider_id, "model_name": model_name, "reply": resp.text}


class OllamaProvider(LLMProvider):
    """Local Ollama REST API provider."""

    provider_id = "ollama"
    display_name = "Ollama (Local)"
    requires_api_key = False
    api_key_env_var = None

    def generate(
        self,
        request: LLMRequest,
        *,
        endpoint_url: str,
        api_key: str | None = None,
    ) -> LLMResponse:
        if not request.model_name.strip():
            raise LLMConfigError("Ollama model name is required. Set it in Settings.")

        url = f"{(endpoint_url or 'http://127.0.0.1:11434').rstrip('/')}/api/chat"
        messages = []
        if request.system_prompt.strip():
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.user_prompt})

        payload: dict = {
            "model": request.model_name.strip(),
            "messages": messages,
            "stream": False,
            "options": {"temperature": request.temperature},
        }
        if request.json_mode:
            payload["format"] = "json"

        try:
            with httpx.Client(timeout=request.timeout_seconds) as client:
                resp = client.post(url, json=payload)
        except httpx.HTTPError as exc:
            raise LLMError(f"Ollama request failed (is Ollama running at {endpoint_url}?): {exc}") from exc

        if resp.status_code >= 400:
            raise LLMError(f"Ollama API error — {_extract_http_error(resp)}")

        data = resp.json()
        output_text = (data.get("message", {}).get("content") or "").strip()
        if not output_text:
            raise LLMError("Ollama returned an empty response.")

        return LLMResponse(
            text=output_text,
            provider_id=self.provider_id,
            model_name=request.model_name,
        )

    def test_connection(
        self,
        *,
        model_name: str,
        endpoint_url: str,
        api_key: str | None = None,
        timeout_seconds: float = 20.0,
    ) -> dict:
        resp = self.generate(
            LLMRequest(
                system_prompt="Reply strictly with valid JSON.",
                user_prompt='Return {"ok": true}',
                model_name=model_name,
                temperature=0.0,
                timeout_seconds=timeout_seconds,
                json_mode=True,
            ),
            endpoint_url=endpoint_url,
            api_key=api_key,
        )
        return {"ok": True, "provider_id": self.provider_id, "model_name": model_name, "reply": resp.text}


class ManualProvider(LLMProvider):
    """Human-in-the-loop copy/paste provider with zero API cost."""

    provider_id = "manual"
    display_name = "Manual (Copy / Paste JSON)"
    requires_api_key = False
    api_key_env_var = None

    def generate(
        self,
        request: LLMRequest,
        *,
        endpoint_url: str,
        api_key: str | None = None,
    ) -> LLMResponse:
        raise LLMConfigError(
            "Manual provider does not make automated API calls. "
            "Use the Copy Prompt / Paste JSON panel in the editor."
        )

    def test_connection(
        self,
        *,
        model_name: str,
        endpoint_url: str,
        api_key: str | None = None,
        timeout_seconds: float = 20.0,
    ) -> dict:
        return {
            "ok": True,
            "provider_id": self.provider_id,
            "model_name": "manual",
            "reply": "Manual copy/paste mode is always ready.",
        }


LLM_REGISTRY: dict[str, LLMProvider] = {
    "gemini": GeminiProvider(),
    "ollama": OllamaProvider(),
    "openai": OpenAIProvider(),
    "manual": ManualProvider(),
}


def get_llm_provider(provider_id: str) -> LLMProvider:
    provider = LLM_REGISTRY.get(provider_id)
    if provider is None:
        raise LLMConfigError(
            f"Unknown LLM provider '{provider_id}'. Supported: {', '.join(sorted(LLM_REGISTRY.keys()))}."
        )
    return provider
