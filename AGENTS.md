# AGENTS.md

Guidelines for AI coding assistants working in `open-english-teacher`.

## 1. Overview & Spec Authority

- **Project**: Single-user, local AI tutor for **British English** pronunciation, targeting **Cambridge B2 First** preparation.
- **v1 MVP Scope**: Pronunciation practice only (no grammar module, no mobile app, no multi-user support).
- **Specs**: `specs.md` at the repository root is the local source of truth when present on disk. It is intentionally gitignored (`/specs.md`) — **never commit or delete `specs.md`**.

## 2. Working Rules

- Work on **one feature at a time**.
- Use **one branch per feature**; never commit feature work directly on `main`, and do not push or merge without explicit user direction.
- **Do not invent the study plan**: the full study plan is designed by Moka in a later phase. The MVP uses a fixed list of B2 themes stored in a plan file.

## 3. Architecture & Stack Conventions

- **Backend (`src/open_english_teacher/`)**: Python (`>=3.12`), FastAPI, LangGraph.
  - Multimodal voice/conversation/transcription model: `google/gemini-3.8-flash` via OpenRouter.
  - Phonetic model: `facebook/wav2vec2-xlsr-53-espeak-cv-ft` (Hugging Face), called as a tool on raw audio and compared against British dictionary phonemes; the phonemes are split by word locally.
- **Database (`src/open_english_teacher/db.py`, `scripts/init_db.py`)**: SQLite at `data/app.db` with the **4 MVP tables only** (`users`, `words`, `sessions`, `sentences`).
  - Use `INTEGER PRIMARY KEY`, UTC ISO-8601 `TEXT` timestamps, `data/`-relative paths, `CHECK` constraints for enums, and matching Pydantic models.
  - Store transcripts, attempts, and user-action events in JSON session logs and audio files on disk under `data/` (never in SQLite).
- **Frontend (`frontend/`)**: React, TypeScript, Vite, Tailwind CSS v4.
  - UI palette: a softened Union Jack blue (`#456399`), red (`#C8102E`) and white, with grey/slate for text and borders. The `blue-*` and `red-*` scales are set in `frontend/src/index.css`. Keep red for wrong words, errors, deleting, recording and the Review count badge only (the Union Jack in the sidebar keeps the real flag colours), and do not use dark navy for large areas — **never use green**.
- **Secrets & Auth**: `.env` holds `OPENROUTER_API_KEY` (and optional `RESET_PIN`); user PINs are stored hashed in `users.pin_hash`.

## 4. TDD, Testing & Verification

- Follow **TDD**: write failing tests before implementing behavior.
- Name tests `test_<what>_<condition>_<result>` and structure every test with explicit `Arrange`, `Act`, and `Assert` comments.
- **Never call real OpenRouter or Hugging Face models** in unit or agent tests — use fake/stub implementations.
- **Backend checks** (with `.venv` active):
  - `ruff check .`
  - `ruff format --check .`
  - `pytest -v`
  - `python scripts/init_db.py`
- **Frontend checks** (inside `frontend/`):
  - `npm run lint`
  - `npm test`
  - `npm run build`

## 5. Copyright & Knowledge Base

- This is a public repository: **never commit** official Cambridge exam texts, questions, or audio, and never commit restricted datasets (such as ISLE). Keep only links or download scripts, and generate original practice sentences.
- Preserve provenance tags (`[Fonte]` vs `[Conoscenza del modello]`) in `knowledge-base/`.
