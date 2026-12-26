# Educational Video Studio

A local-first educational video studio combining AI-generated scripts, structured editable storyboards, template-based Manim animations, decoupled TTS narration adapters, and FFmpeg export.

## Prerequisites (macOS Apple Silicon)

- Python 3.12 (recommended over 3.14+ for compatibility with Manim, PyTorch, and TTS libraries)
- Node.js 20+ and npm
- FFmpeg & FFprobe (`brew install ffmpeg`)
- Optional for later phases:
  - Ollama (Phase 2 local LLM) or an `OPENAI_API_KEY` in `.env`
  - Manim Community Edition + `pango` (Phase 4)
  - A configured TTS engine such as Indic-Speak or an external HTTP/CLI TTS adapter (Phase 5)

## Quick Start (Phase 1)

### 1. Environment Configuration

```bash
cd video-studio
cp .env.example .env
```

Edit `.env` if you want to set `OPENAI_API_KEY` or custom endpoints. Secrets are read strictly from environment variables and never stored in SQLite or returned by APIs.

### 2. Python Virtual Environment & Backend

```bash
/opt/homebrew/bin/python3.12 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt

python backend/manage.py migrate
python backend/manage.py seed_defaults
```

### 3. Frontend Dependencies

```bash
cd frontend
npm install
cd ..
```

## Running Locally

### Terminal 1 — Django Backend

```bash
cd video-studio
source .venv/bin/activate
python backend/manage.py runserver 127.0.0.1:8000
```

### Terminal 2 — Background Worker

```bash
cd video-studio
source .venv/bin/activate
python backend/manage.py run_worker
```

### Terminal 3 — React Frontend

```bash
cd video-studio/frontend
npm run dev
```

Open http://localhost:5173 in your browser. Vite proxies `/api` requests to `http://127.0.0.1:8000`.

## Running Tests & Checks

```bash
# Backend tests
cd video-studio
source .venv/bin/activate
python backend/manage.py test

# Frontend type-check & production build
cd video-studio/frontend
npm run build
```

## Architecture Notes

- **Database**: SQLite with WAL mode, `busy_timeout=5000`, and `synchronous=NORMAL` enabled on every connection. Job claiming is designed to be portable to PostgreSQL.
- **On-screen text**: English/Latin technical terminology only (no Devanagari on video). Hindi and Hinglish are narration-only.
- **TTS decoupling**: `backend/core/tts/` defines a provider-independent `TTSProvider` interface and registry so Indic-Speak, local HTTP TTS services, CLI adapters, or cloud adapters can be swapped without coupling backend dependencies.
- **Security**: No `shell=True`, no LLM-generated Python execution, strict template registry enforcement, and path traversal validation under `storage/projects/`.
