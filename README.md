# open-english-teacher

An AI agent that helps you practise and improve your British English pronunciation for the **Cambridge B2 First** exam.

## MVP Scope (v1)

- **Pronunciation practice** on Cambridge B2 themes, with per-word feedback grouped into short, focused blocks.
- **Voice interaction & transcription** using `google/gemini-3.8-flash` via OpenRouter.
- **Phoneme scoring** using `facebook/wav2vec2-xlsr-53-espeak-cv-ft` compared against a British phonetic dictionary.

How voice input works and how to test it: [`docs/VOICE_INPUT.md`](docs/VOICE_INPUT.md).

## Tech Stack

- **Backend**: Python, FastAPI, LangGraph, SQLite
- **Models**: OpenRouter (`google/gemini-3.8-flash`), Hugging Face (`facebook/wav2vec2-xlsr-53-espeak-cv-ft`)
- **Frontend**: React, Tailwind CSS, HTML
- **Testing & Quality**: `pytest`, Pydantic, `ruff`, `pre-commit`
- **Infrastructure**: Local or Docker container

## Local Development

Quick setup (needs Python 3.12+ and Node.js; downloads all packages, the phoneme model and Whisper, well over 1 GB):

```bash
python scripts/first_setup.py
```

Then set `OPENROUTER_API_KEY` in `.env` and start the API (step 5) and the frontend (`npm run dev`). Or install by hand:

1. Create and activate a virtual environment:

   - **Windows (PowerShell):**
     ```powershell
     python -m venv .venv
     .venv\Scripts\Activate.ps1
     ```
   - **Linux / macOS:**
     ```bash
     python -m venv .venv
     source .venv/bin/activate
     ```

2. Install development dependencies:

   ```bash
   pip install -r requirements-dev.txt
   ```

3. Configure environment variables:

   ```bash
   cp .env.example .env
   ```

   Set your `OPENROUTER_API_KEY` in `.env`.

4. Initialize the local SQLite database (creates `data/app.db` with empty tables):

   ```bash
   python scripts/init_db.py
   ```

5. Run the API server:

   ```bash
   uvicorn open_english_teacher.main:app --reload
   ```

6. Optional (the quick setup already does this): enable the pronunciation check. Without it the tutor still chats, but says nothing about how you sounded.

   ```bash
   pip install -r requirements-phonetic.txt
   python scripts/download_phonetic_assets.py
   ```

   This downloads about 1.3 GB (the phoneme model) and the [Britfone](https://github.com/JoseLlarena/Britfone) British dictionary (MIT).

7. Run backend linting and tests:

   ```bash
   ruff check .
   ruff format --check .
   pytest
   ```

### Frontend

1. Install dependencies:

   ```bash
   cd frontend
   npm install
   ```

2. Run the Vite dev server (proxies `/api` and `/health` to `http://127.0.0.1:8000`):

   ```bash
   npm run dev
   ```

3. Run frontend linting, tests, and build:

   ```bash
   npm run lint
   npm test
   npm run build
   ```

## License

See [LICENSE](LICENSE).
