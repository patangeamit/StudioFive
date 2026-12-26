# Local Kokoro TTS Service (`mlx-audio`)

Decoupled OpenAI-compatible HTTP TTS server using the locally cached `mlx-community/Kokoro-82M-bf16` model on Apple Silicon. Runs in its own `.venv` so ML/PyTorch/MLX dependencies never clash with Django or Manim.

## Start the Server

```bash
cd /Users/amit/Developer/Studio/video-studio/services/kokoro-tts
source .venv/bin/activate
python server.py
```

By default it listens on:

```text
http://127.0.0.1:8880
```

## Connect in Video Studio

1. Open **Settings** in Video Studio.
2. Select **Kokoro (HTTP Endpoint)**.
3. Set **Service Endpoint** to `http://127.0.0.1:8880`.
4. Set **Model Name** to `kokoro`.
5. Set **Default Speaker / Voice** to e.g.:
   - Hindi: `hf_alpha`, `hf_beta`, `hm_omega`, `hm_psi`
   - English: `af_heart`, `am_michael`, `am_adam`, `bf_emma`, `bm_daniel`
6. Click **Save Settings**.

## Endpoints

- `GET /health` — server & model load state
- `GET /v1/audio/voices` — curated Hindi & English voice IDs
- `POST /v1/audio/speech` — OpenAI-compatible WAV synthesis endpoint

## Setup Notes

- Uses the isolated `.venv` inside `services/kokoro-tts/` so `mlx-audio`/`torch`/`pydantic 2.14` never conflict with the main Django + Manim `.venv`.
- Removes unused `spacy-curated-transformers` / `curated-transformers` packages (incompatible with `torch 2.16+` which removed `torch.jit.script`, and not needed by `en_core_web_sm`).
- Long Hindi/Hinglish inputs are automatically chunked at sentence boundaries (`।`, `.`, `?`, `!`, newlines) before hitting `EspeakG2P` to avoid truncation.
