"""Local OpenAI-compatible Kokoro TTS HTTP server powered by mlx-audio on Apple Silicon.

Uses the cached `mlx-community/Kokoro-82M-bf16` model by default and exposes:
  - GET  /health
  - GET  /v1/audio/voices
  - POST /v1/audio/speech   (matches KokoroHttpAdapter in backend/core/tts/providers.py)
"""

from __future__ import annotations

import io
import os
import re
import threading
from contextlib import asynccontextmanager
from typing import Optional

import numpy as np
import soundfile as sf
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

MODEL_ID = os.getenv("KOKORO_MODEL_ID", "mlx-community/Kokoro-82M-bf16")
DEFAULT_VOICE = os.getenv("KOKORO_DEFAULT_VOICE", "af_heart")
DEFAULT_SAMPLE_RATE = 24000

CURATED_VOICES = [
    {"id": "hf_alpha", "label": "hf_alpha (Hindi Female)", "language": "hi"},
    {"id": "hf_beta", "label": "hf_beta (Hindi Female)", "language": "hi"},
    {"id": "hm_omega", "label": "hm_omega (Hindi Male)", "language": "hi"},
    {"id": "hm_psi", "label": "hm_psi (Hindi Male)", "language": "hi"},
    {"id": "af_heart", "label": "af_heart (US English Female)", "language": "en-US"},
    {"id": "am_michael", "label": "am_michael (US English Male)", "language": "en-US"},
    {"id": "am_adam", "label": "am_adam (US English Male)", "language": "en-US"},
    {"id": "bf_emma", "label": "bf_emma (UK English Female)", "language": "en-GB"},
    {"id": "bm_daniel", "label": "bm_daniel (UK English Male)", "language": "en-GB"},
]

_model = None
_model_lock = threading.Lock()
_synth_lock = threading.Lock()


def _load_model():
    global _model
    if _model is not None:
        return _model
    with _model_lock:
        if _model is None:
            from mlx_audio.tts.utils import load_model

            _model = load_model(MODEL_ID)
    return _model


def _infer_lang_code(voice: str) -> str:
    """Map Kokoro voice prefix to its language code (e.g. hf_alpha -> 'h', bf_emma -> 'b')."""
    v = (voice or "").strip().lower()
    if v.startswith(("hf_", "hm_")):
        return "h"
    if v.startswith(("bf_", "bm_")):
        return "b"
    if v.startswith(("ef_", "em_")):
        return "e"
    if v.startswith(("ff_",)):
        return "f"
    if v.startswith(("jf_", "jm_")):
        return "j"
    if v.startswith(("zf_", "zm_")):
        return "z"
    return "a"


def _to_numpy_1d(audio_chunk) -> np.ndarray:
    arr = np.asarray(audio_chunk, dtype=np.float32)
    return np.squeeze(arr).reshape(-1)


def _split_for_hindi(text: str, max_chars: int = 220) -> list[str]:
    """Split long Hindi/Hinglish text on sentence boundaries so EspeakG2P doesn't truncate."""
    parts = [p.strip() for p in re.split(r"(?<=[।.?!])\s+|\n+", text) if p.strip()]
    if not parts:
        return [text]
    chunks: list[str] = []
    current = ""
    for part in parts:
        if not current:
            current = part
        elif len(current) + 1 + len(part) <= max_chars:
            current = f"{current} {part}"
        else:
            chunks.append(current)
            current = part
    if current:
        chunks.append(current)
    return chunks


class SpeechRequest(BaseModel):
    model: Optional[str] = "kokoro"
    input: str = Field(..., min_length=1)
    voice: Optional[str] = DEFAULT_VOICE
    response_format: Optional[str] = "wav"
    speed: Optional[float] = Field(default=1.0, ge=0.5, le=2.0)
    lang_code: Optional[str] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Preload model once so first synthesis request is instant
    try:
        _load_model()
    except Exception as exc:
        print(f"[kokoro-tts] Warning: deferred model load due to startup error: {exc}", flush=True)
    yield


app = FastAPI(title="Local Kokoro MLX TTS Server", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_id": MODEL_ID,
        "model_loaded": _model is not None,
        "default_voice": DEFAULT_VOICE,
    }


@app.get("/v1/audio/voices")
def list_voices():
    return {"voices": CURATED_VOICES}


@app.post("/v1/audio/speech")
def create_speech(req: SpeechRequest):
    text = req.input.strip()
    if not text:
        raise HTTPException(status_code=400, detail="input text cannot be empty.")

    voice = (req.voice or DEFAULT_VOICE).strip()
    lang_code = (req.lang_code or _infer_lang_code(voice)).strip()
    speed = max(0.5, min(2.0, float(req.speed or 1.0)))

    try:
        model = _load_model()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Failed to load Kokoro model: {exc}") from exc

    chunks: list[np.ndarray] = []
    sample_rate = DEFAULT_SAMPLE_RATE

    segments = _split_for_hindi(text) if lang_code == "h" else [text]
    try:
        with _synth_lock:
            for seg in segments:
                results = model.generate(
                    text=seg,
                    voice=voice,
                    speed=speed,
                    lang_code=lang_code,
                )
                for item in results:
                    audio_data = getattr(item, "audio", None)
                    if audio_data is None:
                        continue
                    item_sr = getattr(item, "sample_rate", None)
                    if item_sr:
                        sample_rate = int(item_sr)
                    arr = _to_numpy_1d(audio_data)
                    if arr.size > 0:
                        chunks.append(arr)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Kokoro synthesis failed: {exc}") from exc

    if not chunks:
        raise HTTPException(status_code=500, detail="Kokoro returned no audio samples.")

    waveform = np.concatenate(chunks)
    buf = io.BytesIO()
    sf.write(buf, waveform, sample_rate, format="WAV", subtype="PCM_16")
    return Response(content=buf.getvalue(), media_type="audio/wav")


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("KOKORO_HOST", "127.0.0.1")
    port = int(os.getenv("KOKORO_PORT", "8880"))
    uvicorn.run(app, host=host, port=port)
