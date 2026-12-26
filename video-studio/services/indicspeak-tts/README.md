# Local Indic-Speak Hinglish/Hindi TTS Service

Decoupled FastAPI server wrapping **`iniquitous/indic-speak-mlx-4bit`** (~1.8 GB MLX 4-bit LM with patched Llama-3 RoPE config + bundled `tts_mlx.py` & `vocos/` decoder) on Apple Silicon.

Runs in its own isolated `.venv` on port **`8890`** with lazy loading and **5-minute idle auto-unload** so it plays nicely on a 16 GB unified-memory Mac.

## Start the Server

```bash
cd /Users/amit/Developer/Studio/video-studio/services/indicspeak-tts
source .venv/bin/activate
python server.py
```

Default URL to add in Video Studio **Settings** → **Indic-Speak** → **Service Endpoint**:

```text
http://127.0.0.1:8890
```

## Endpoints

- `GET /health` — live model state (`unloaded` | `loading` | `loaded` | `generating` | `unloading` | `error`), device, dtype, and `idle_seconds_remaining`
- `GET /voices` — recommended voices (`Amit`, `Kavya`, etc.) and delivery styles (`educational lecture`, etc.)
- `POST /synthesize` — `{ text, speaker, style, temperature, top_p, speed, language }` → `audio/wav` (`PCM_16`, `24000 Hz`, mono)
- `POST /unload` — immediately releases the 6.6 GB model from unified memory

## Environment Overrides

- `INDICSPEAK_IDLE_TIMEOUT` (default `300` seconds)
- `INDICSPEAK_DEVICE` (default `mps`; falls back to `cpu` if MPS unavailable)
- `INDICSPEAK_PORT` (default `8890`)
- `INDICSPEAK_MODEL_DIR` (optional explicit path to cached HF snapshot)
