# Implementation Plan — Educational Video Studio (`video-studio/`)

## 1. Environment Check Summary

Inspected on `arm64` macOS `27.0`:
- **Python**: System default is `3.14.2`, Homebrew has `3.11.18`, `3.12.16`, and `3.15.2`, plus `uv` is installed.
  - **Decision**: Use **`/opt/homebrew/bin/python3.12`** for the backend `.venv` to maximize compatibility with Django, Pydantic, Manim CE, and PyTorch/TTS packages later.
- **Node.js**: `v26.0.0` / `npm 11.12.1` (ready for React + Vite + TypeScript).
- **FFmpeg / FFprobe**: `9.1` installed via Homebrew.
- **Not yet installed on PATH**: `manim`, `ollama`, `pango` (not needed for Phase 1; we will address these in Phases 2 and 4 without downloading large models automatically).

---

## 2. Locked-In Architectural Decisions

| Area | Decision |
| --- | --- |
| **Repo layout** | `/Users/amit/Developer/Studio/video-studio/` (keeping [initial](file:///Users/amit/Developer/Studio/initial) untouched at the root). |
| **On-screen text** | **No Devanagari on video.** On-screen Manim text stays English/Latin technical terminology; Hindi/Hinglish is narration-only. LLM prompts and Pydantic schemas will enforce this in Phases 2–4. |
| **TTS decoupling** | Clean `TTSProvider` abstract interface + `TTSRegistry` isolating backends from Django. Supports in-process adapters (e.g., Indic-Speak), **local HTTP service adapters** (so a heavy TTS engine can run in its own venv/process if needed), **CLI/subprocess adapters** (e.g., macOS `say`, Piper, Kokoro CLI), and optional cloud/custom API adapters. All return a canonical result object and WAV output; unconfigured providers report accurate setup status and never fake audio. |
| **Database concurrency (SQLite -> Postgres)** | Enable SQLite **WAL mode** + `busy_timeout` + `synchronous=NORMAL` on connection init in Phase 1. Keep job claiming portable to Postgres: wrap claiming in `transaction.atomic()` with conditional status update (`WHERE status = 'pending'`) on SQLite and `select_for_update(skip_locked=True)` when the DB vendor is PostgreSQL. |
| **FFmpeg concat consistency** | In Phase 6, every scene clip is probed with `ffprobe` against the canonical export profile (`1920x1080`, `60 FPS`, `H.264`, `yuv420p`, `AAC`, consistent sample rate/channels). If a Manim output differs in any property, FFmpeg re-encodes it to match before concatenation. |
| **Secrets & local-first security** | Store only non-secret config in SQLite (`ProviderConfiguration`). API keys come from `.env` / environment variables and are never returned by APIs or logged. Validate all file paths inside `storage/projects/` to prevent path traversal, and never use `shell=True`. |

---

## 3. Data Model & API Design (Refined)

Filling the gaps noted in `initial`:

### Models
1. **`Project`**
   - `id` (UUID), `title`, `description`, `language` (`hindi` | `hinglish`), `target_duration_seconds`, `audience`, `technical_depth`, `theme_id`, `tts_provider_id`, `speaker_id`, `additional_instructions`, `export_width` (default `1920`), `export_height` (default `1080`), `export_fps` (default `60`), `status` (`draft` | `script_ready` | `storyboard_ready` | `rendering` | `completed` | `failed`), `current_stage` (`script` | `storyboard` | `preview` | `export`), `created_at`, `updated_at`.
2. **`ScriptSection`** (scaffolded in Phase 1 migrations, UI active in Phase 2)
   - `id` (UUID), `project`, `title`, `content`, `key_concepts` (JSON list), `explanation_objectives` (JSON list), `position`, `estimated_duration_seconds`, `created_at`, `updated_at`.
3. **`StoryboardScene`** (scaffolded in Phase 1 migrations, UI active in Phase 3)
   - `id` (UUID), `project`, `script_section` (nullable FK), `title`, `narration`, `visual_objective`, `template_id`, `visual_config` (JSON), `transition_config` (JSON), `position`, `estimated_duration_seconds`, `actual_audio_duration_seconds`, `audio_file_path`, `video_file_path`, `preview_video_path`, `audio_hash`, `video_hash`, `audio_status`, `video_status`, `created_at`, `updated_at`.
4. **`GenerationJob`** (scaffolded in Phase 1 migrations, worker active in Phases 2/4/5/6)
   - `id` (UUID), `project`, `scene` (nullable FK), `job_type`, `status` (`pending` | `running` | `completed` | `failed` | `cancelled`), `progress` (`0–100`), `payload` (JSON), `result` (JSON), `error_message`, `attempt_count`, `created_at`, `started_at`, `completed_at`.
   - Partial/index support for fast pending job polling and preventing duplicate active jobs per scene.
5. **`ProviderConfiguration`**
   - `id` (UUID), `category` (`llm` | `tts`), `provider_id`, `display_name`, `is_active`, `model_name`, `endpoint_url`, `default_speaker`, `settings` (JSON — e.g., `temperature`, `max_tokens`, `timeout_seconds`, extra adapter options), `api_key_env_var` (reference name only, never the key value itself), `updated_at`.

### API Additions Beyond `initial`
- `GET /api/health/` — backend status, DB engine/WAL state, FFmpeg/FFprobe availability, active LLM/TTS provider readiness.
- `GET /api/projects/{id}/jobs/` — list/poll jobs for a project.
- `GET /api/projects/{id}/export/` — stream/download final MP4 (with HTTP Range support in Phase 6).
- `GET /api/scenes/{id}/media/<audio|preview|video>/` — safe, path-validated media streaming (Phase 4–6).
- `GET /api/providers/` — list registered LLM & TTS provider capabilities and setup status (never returning secrets).

---

## 4. Repository Structure

```text
/Users/amit/Developer/Studio/
├── initial                     # untouched original spec
└── video-studio/
    ├── frontend/               # React + Vite + TypeScript + React Router + plain CSS / CSS Modules
    │   ├── src/
    │   │   ├── components/     # Sidebar, Header, StatusBadge, Modal, EmptyState, Toast, etc.
    │   │   ├── pages/          # Dashboard, Projects, ProjectWorkspace, Templates, Settings
    │   │   ├── features/
    │   │   │   ├── projects/
    │   │   │   ├── script-editor/
    │   │   │   ├── storyboard/
    │   │   │   ├── timeline/
    │   │   │   ├── templates/
    │   │   │   ├── audio/
    │   │   │   └── rendering/
    │   │   ├── services/       # typed fetch API client
    │   │   ├── hooks/
    │   │   ├── types/
    │   │   └── styles/         # design tokens, reset, layout
    │   ├── index.html
    │   ├── package.json
    │   ├── tsconfig.json
    │   └── vite.config.ts
    ├── backend/
    │   ├── config/             # settings, urls, wsgi, db_signals (SQLite WAL)
    │   ├── apps/
    │   │   ├── projects/
    │   │   ├── scripts/
    │   │   ├── storyboards/
    │   │   ├── providers/
    │   │   ├── rendering/
    │   │   └── jobs/
    │   ├── core/
    │   │   ├── ai/             # LLM provider interface (Phase 2)
    │   │   ├── tts/            # Decoupled TTS provider interface & registry (Phase 1 boundary, Phase 5 impls)
    │   │   ├── manim_engine/   # registry/base/templates/themes/utils (Phase 4)
    │   │   └── media/          # FFmpeg/FFprobe helpers (Phase 6)
    │   ├── manage.py
    │   └── requirements.txt    # pinned Phase 1 dependencies
    ├── storage/
    │   └── projects/
    ├── docs/
    ├── .env.example
    ├── .gitignore
    └── README.md
```

---

## 5. Phase 1 Scope (What We Build Now)

1. **Scaffold `video-studio/`**, `.gitignore`, `.env.example`, and initial `README.md` with local macOS startup instructions.
2. **Backend (Django + DRF + SQLite with WAL)**
   - Create Python 3.12 venv at `video-studio/.venv`.
   - Install and pin Phase 1 packages (`Django`, `djangorestframework`, `django-cors-headers`, `pydantic`, `python-dotenv`, `pytest`, `pytest-django` — no heavy ML/Manim/PyTorch installs in Phase 1).
   - Configure SQLite WAL mode + busy timeout via Django `connection_created` signal.
   - Implement models & initial migrations for `Project`, `ScriptSection`, `StoryboardScene`, `GenerationJob`, `ProviderConfiguration`.
   - Seed default non-secret `ProviderConfiguration` rows (idempotent migration/command) for `ollama`, `openai`, and TTS boundary providers (`indic_speak` as unconfigured placeholder, plus extensible registry metadata).
   - Build Phase 1 DRF endpoints:
     - `GET /api/health/`
     - `GET/POST /api/projects/`
     - `GET/PATCH/DELETE /api/projects/{id}/`
     - `GET /api/projects/{id}/jobs/`
     - `GET /api/providers/`
     - `GET/PATCH /api/settings/`
     - `GET /api/themes/` & `GET /api/templates/` (returning real registry metadata; marked clearly as implemented vs. upcoming so nothing fakes functionality).
   - Add automated Django/DRF tests covering Project CRUD, validation, SQLite WAL pragmas, settings masking (no secrets returned), and health check.
3. **Frontend (React + Vite + TypeScript)**
   - Dark charcoal creative-tool design system (CSS variables, crisp borders, restrained steel-blue/amber accents, clean sans + monospace fonts, no flashy gradients/glassmorphism).
   - Persistent sidebar navigation (`Dashboard`, `Projects`, `Templates`, `Settings`) + system readiness indicator from `/api/health/`.
   - **Dashboard**: recent projects list with status badge, last modified date, summary metrics that come from real API data, and Create New Project action.
   - **Projects**: full searchable/filterable list, edit/delete with confirmation modal, and Create Project form (all fields: title, description, target duration, language `Hindi`/`Hinglish`, audience, technical depth, visual theme, TTS provider/speaker, additional instructions).
   - **Project Workspace** (`/projects/:id`): real project header, status & stage bar (`Script` / `Storyboard` / `Preview` / `Export`), editable project metadata drawer/panel, and clean empty states stating which phase unlocks generation (no dead buttons or fake data).
   - **Templates & Themes**: lists registered templates and theme palettes from the backend API.
   - **Settings**: live LLM & TTS provider configuration backed by `GET/PATCH /api/settings/`, showing secret env-var names and live readiness status (never exposing raw API keys).
   - Vite dev proxy `/api` -> `http://127.0.0.1:8000`.
4. **Verification**
   - Run backend unit/API tests (`manage.py test` / `pytest`).
   - Run frontend TypeScript check + production build (`npm run build`).
   - Start backend and verify `/api/health/`, project creation/update/delete, and SQLite WAL mode live.
   - Verify frontend renders cleanly and communicates with the backend.

---

## 6. Subsequent Phases (Unchanged Roadmap, Updated for Decisions)

- **Phase 2 — AI Integration**: `LLMProvider` abstraction (Ollama + OpenAI), Pydantic script schema, Stage A script generation job + Script Editor UI. Enforces English-only on-screen text rules in prompts.
- **Phase 3 — Storyboard**: Stage B storyboard generation + Pydantic validation with bounded repair retries, drag-and-drop scene cards, structured scene editing panel, template selector.
- **Phase 4 — Manim Engine**: Install Manim CE + `pango`, implement `TEMPLATE_REGISTRY`, 5 core templates (`title_animation`, `flow_diagram`, `architecture_diagram`, `code_walkthrough`, `step_by_step`), 3 visual themes, subprocess-based preview rendering.
- **Phase 5 — Decoupled TTS**: Flesh out `TTSProvider` adapters (Indic-Speak adapter boundary, HTTP microservice TTS adapter, optional CLI adapter like macOS `say`/Piper/Kokoro so the studio can be tested end-to-end even before Indic-Speak is configured), per-scene WAV generation & playback.
- **Phase 6 — Timeline & Final Rendering**: Horizontal timeline synced with storyboard, persistent Django worker command with Postgres-portable job claiming, FFmpeg/FFprobe canonical format checking with automatic re-encoding fallback, audio-first timing, final MP4 export with Range playback.
- **Phase 7 — Reliability**: Content-hash caching, storyboard snapshots/revisions, retry/cancel recovery, full test suite, and troubleshooting docs.
