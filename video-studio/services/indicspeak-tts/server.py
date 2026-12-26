"""Local Indic-Speak Hinglish/Hindi TTS server using `iniquitous/indic-speak-mlx-4bit`.

Memory-aware design for 16 GB Apple Silicon Macs:
- Uses the community MLX 4-bit model (~1.8 GB LM weights, patched Llama-3 RoPE config)
  via its bundled `tts_mlx.py` (`MLXTTS` + `speak_long` with silence trimming).
- Lazy-loads on the first `/synthesize` call.
- Auto-unloads after `INDICSPEAK_IDLE_TIMEOUT` seconds (default 300s / 5 min).
- Exposes `POST /unload` to release RAM immediately and `GET /health` with live state cues.
"""

from __future__ import annotations

import gc
import io
import os
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

import numpy as np
import soundfile as sf
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

SERVICE_DIR = Path(__file__).resolve().parent
MLX4_DIR = Path(
    os.getenv("INDICSPEAK_MLX_DIR", str(SERVICE_DIR / "models" / "indic-speak-mlx-4bit"))
)
MODEL_ID = os.getenv("INDICSPEAK_MODEL_ID", "iniquitous/indic-speak-mlx-4bit")
IDLE_TIMEOUT_SECONDS = max(30, int(os.getenv("INDICSPEAK_IDLE_TIMEOUT", "300")))
DECODE_DEVICE = os.getenv("INDICSPEAK_DECODE_DEVICE", "cpu")

VOICES = [
    {"id": "Amit", "label": "Amit (Hindi Male — Lectures & Explainers)", "language": "hi-en", "description": "Mid register, balanced; great for e-learning."},
    {"id": "Kavya", "label": "Kavya (Hindi Female — Clear E-Learning)", "language": "hi-en", "description": "Balanced low-mid register, composed."},
    {"id": "Chinmay", "label": "Chinmay (Marathi Male — Warm Teacher)", "language": "mr-en", "description": "Articulate bright tenor, cross-lingual."},
    {"id": "Anagha", "label": "Anagha (Marathi Female — Broadcast Host)", "language": "mr-en", "description": "Polished and clear, cross-lingual."},
    {"id": "Sourav", "label": "Sourav (Bengali Male — Anchor)", "language": "bn-en", "description": "Confident low register, cross-lingual."},
    {"id": "Ishita", "label": "Ishita (Bengali Female — Lively)", "language": "bn-en", "description": "Bright upper register, cross-lingual."},
    {"id": "Zaid", "label": "Zaid (Urdu Male — Formal)", "language": "ur-en", "description": "Deep refined register, cross-lingual."},
    {"id": "Saba", "label": "Saba (Urdu Female — Literary)", "language": "ur-en", "description": "Velvet alto, cross-lingual."},
    {"id": "Parth", "label": "Parth (Gujarati Male — Energetic)", "language": "gu-en", "description": "Animated tenor, cross-lingual."},
    {"id": "Dhara", "label": "Dhara (Gujarati Female — Patient)", "language": "gu-en", "description": "Unhurried tutorial pace, cross-lingual."},
    {"id": "Arun", "label": "Arun (Tamil Male — Commanding)", "language": "ta-en", "description": "Deep and brisk, cross-lingual."},
    {"id": "Anitha", "label": "Anitha (Tamil Female — Professional)", "language": "ta-en", "description": "Warm composed alto, cross-lingual."},
]

STYLES = [
    "",
    "HAPPY",
    "SAD",
    "ANGER",
    "FEAR",
    "SURPRISE",
    "DISGUST",
]


def _clear_device_cache() -> None:
    gc.collect()
    try:
        import mlx.core as mx

        mx.clear_cache()
    except Exception:
        pass
    try:
        import torch

        if torch.backends.mps.is_available():
            torch.mps.empty_cache()
    except Exception:
        pass


class ModelManager:
    def __init__(self, idle_timeout_seconds: int) -> None:
        self.idle_timeout_seconds = idle_timeout_seconds
        self._lock = threading.Lock()
        self._state = "unloaded"  # unloaded | loading | loaded | generating | unloading | error
        self._tts = None
        self._speak_long = None
        self._device = "mlx"
        self._dtype = "mlx-4bit"
        self._last_used_monotonic: float | None = None
        self._last_error: str | None = None
        self._stop_event = threading.Event()
        self._reaper_thread: threading.Thread | None = None

    def start_reaper(self) -> None:
        if self._reaper_thread and self._reaper_thread.is_alive():
            return
        self._stop_event.clear()
        self._reaper_thread = threading.Thread(target=self._reap_loop, daemon=True)
        self._reaper_thread.start()

    def stop_reaper(self) -> None:
        self._stop_event.set()

    def _reap_loop(self) -> None:
        while not self._stop_event.wait(timeout=5.0):
            with self._lock:
                if (
                    self._state == "loaded"
                    and self._tts is not None
                    and self._last_used_monotonic is not None
                ):
                    elapsed = time.monotonic() - self._last_used_monotonic
                    if elapsed >= self.idle_timeout_seconds:
                        self._unload_locked(reason=f"idle timeout ({self.idle_timeout_seconds}s)")

    def status(self) -> dict:
        with self._lock:
            remaining = None
            if self._state == "loaded" and self._last_used_monotonic is not None:
                remaining = max(
                    0,
                    int(round(self.idle_timeout_seconds - (time.monotonic() - self._last_used_monotonic))),
                )
            elif self._state == "generating":
                remaining = self.idle_timeout_seconds
            return {
                "status": "ok",
                "model_id": MODEL_ID,
                "model_loaded": self._tts is not None,
                "model_state": self._state,
                "device": self._device,
                "dtype": self._dtype,
                "backend": "mlx",
                "idle_timeout_seconds": self.idle_timeout_seconds,
                "idle_seconds_remaining": remaining,
                "last_error": self._last_error,
            }

    def _ensure_loaded_locked(self):
        if self._tts is not None:
            return self._tts, self._speak_long
        self._state = "loading"
        self._last_error = None
        try:
            if not (MLX4_DIR / "model.safetensors").is_file():
                raise RuntimeError(
                    f"MLX 4-bit weights not found at {MLX4_DIR / 'model.safetensors'}."
                )

            # snac 1.2.1 uses @torch.jit.script, removed in torch 2.16+
            import torch

            if not hasattr(torch.jit, "script"):
                torch.jit.script = lambda fn, *args, **kwargs: fn

            model_dir_str = str(MLX4_DIR.resolve())
            if model_dir_str not in sys.path:
                sys.path.insert(0, model_dir_str)

            from tts_mlx import MLXTTS, speak_long

            decode_dev = DECODE_DEVICE
            if decode_dev == "mps" and not torch.backends.mps.is_available():
                decode_dev = "cpu"

            self._tts = MLXTTS(mlx_path=MLX4_DIR, decode_device=decode_dev)
            self._speak_long = speak_long
            self._state = "loaded"
            self._last_used_monotonic = time.monotonic()
            print(
                f"[indicspeak-tts] Loaded {MODEL_ID} from {MLX4_DIR} (decode={decode_dev})",
                flush=True,
            )
            return self._tts, self._speak_long
        except Exception as exc:
            self._tts = None
            self._speak_long = None
            self._state = "error"
            self._last_error = str(exc)
            _clear_device_cache()
            raise

    def _unload_locked(self, reason: str = "manual") -> bool:
        if self._tts is None:
            self._state = "unloaded"
            self._last_used_monotonic = None
            return False
        self._state = "unloading"
        print(f"[indicspeak-tts] Unloading model ({reason})...", flush=True)
        try:
            del self._tts
        finally:
            self._tts = None
            self._speak_long = None
            self._last_used_monotonic = None
            self._state = "unloaded"
            _clear_device_cache()
        print("[indicspeak-tts] Model unloaded and memory released.", flush=True)
        return True

    def unload(self) -> bool:
        with self._lock:
            if self._state == "generating":
                raise RuntimeError("Cannot unload while synthesis is actively running.")
            return self._unload_locked(reason="manual /unload request")

    def synthesize(
        self,
        *,
        text: str,
        speaker: str,
        style: str,
        temperature: float,
        top_p: float,
    ) -> tuple[np.ndarray, int]:
        with self._lock:
            tts, speak_long = self._ensure_loaded_locked()
            self._state = "generating"
            try:
                wav, stats = speak_long(
                    tts,
                    text,
                    gap_s=0.22,
                    speaker=speaker,
                    style=style,
                    temperature=temperature,
                    top_p=top_p,
                    repetition_penalty=1.2,
                )
                for i, st in enumerate(stats):
                    print(
                        f"[indicspeak-tts] sent {i + 1}/{len(stats)}: "
                        f"{st.get('audio_s', 0):.2f}s | {st.get('tok_per_s', 0):.1f} tok/s | "
                        f"rtf={st.get('rtf', 0):.2f} | hit_cap={st.get('hit_cap', False)}",
                        flush=True,
                    )
                if wav.size == 0:
                    raise RuntimeError("Indic-Speak emitted no audio samples.")
                return np.asarray(wav, dtype=np.float32), tts.sample_rate
            except Exception as exc:
                self._last_error = str(exc)
                raise
            finally:
                if self._tts is not None:
                    self._state = "loaded"
                    self._last_used_monotonic = time.monotonic()


manager = ModelManager(idle_timeout_seconds=IDLE_TIMEOUT_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    manager.start_reaper()
    yield
    manager.stop_reaper()


app = FastAPI(title="Local Indic-Speak MLX 4-bit TTS Server", version="2.0.0", lifespan=lifespan)


class SynthesizeRequest(BaseModel):
    text: str = Field(..., min_length=1)
    speaker: Optional[str] = "Amit"
    style: Optional[str] = ""
    temperature: Optional[float] = Field(default=0.6, ge=0.0, le=1.5)
    top_p: Optional[float] = Field(default=0.9, ge=0.1, le=1.0)
    speed: Optional[float] = Field(default=1.0, ge=0.5, le=2.0)
    language: Optional[str] = "hinglish"


@app.get("/health")
def health():
    return manager.status()


@app.get("/voices")
def voices():
    return {"voices": VOICES, "styles": STYLES}


@app.post("/unload")
def unload():
    try:
        unloaded = manager.unload()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"unloaded": unloaded, **manager.status()}


@app.post("/synthesize")
def synthesize(req: SynthesizeRequest):
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="text cannot be empty.")
    # Upstream README notes lowercase delivery tags like "educational lecture" are less reliable
    raw_style = (req.style or "").strip()
    style = raw_style if raw_style.isupper() else ""
    try:
        waveform, sr = manager.synthesize(
            text=text,
            speaker=(req.speaker or "Amit").strip(),
            style=style,
            temperature=float(req.temperature if req.temperature is not None else 0.6),
            top_p=float(req.top_p if req.top_p is not None else 0.9),
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Indic-Speak synthesis failed: {exc}") from exc

    buf = io.BytesIO()
    sf.write(buf, waveform, sr, format="WAV", subtype="PCM_16")
    return Response(content=buf.getvalue(), media_type="audio/wav")


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("INDICSPEAK_HOST", "127.0.0.1")
    port = int(os.getenv("INDICSPEAK_PORT", "8890"))
    uvicorn.run(app, host=host, port=port)
