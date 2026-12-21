# open-english-teacher

An AI agent that helps you practise and improve your British English pronunciation for the **Cambridge B2 First** exam.

## MVP Scope (v1)

- **Pronunciation practice** on Cambridge B2 themes, with per-word feedback grouped into short, focused blocks.
- **Voice interaction & transcription** using `google/gemini-3.8-flash` via OpenRouter.
- **Phoneme scoring** using `facebook/wav2vec2-xlsr-53-espeak-cv-ft` compared against a British phonetic dictionary.

## Tech Stack

- **Backend**: Python, FastAPI, LangGraph, SQLite
- **Models**: OpenRouter (`google/gemini-3.8-flash`), Hugging Face (`facebook/wav2vec2-xlsr-53-espeak-cv-ft`)
- **Frontend**: React, Tailwind CSS, HTML
- **Testing & Quality**: `pytest`, Pydantic, `ruff`, `pre-commit`
- **Infrastructure**: Local or Docker container

## Local Development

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

4. Run the API server:

   ```bash
   uvicorn open_english_teacher.main:app --reload
   ```

5. Run linting and tests:

   ```bash
   ruff check .
   ruff format --check .
   pytest
   ```

## License

See [LICENSE](LICENSE).
