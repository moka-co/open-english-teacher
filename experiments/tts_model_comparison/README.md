# Which British English TTS model for spoken pronunciation examples?

Exploratory spike comparing **local open-source ONNX models (A)**, **Microsoft Edge TTS (B)**, and **OpenRouter audio output (C)** across 3 tricky single words and 4 Cambridge B2 First practice sentences.

> **Status**: Exploratory throwaway benchmark (`compare_tts_models.py`). Generated audio clips live in `experiments/tts_model_comparison/samples/` (gitignored) and downloaded local weights live in `data/tts_experiment_models/` (gitignored).

## Reproduce

With `.venv` active (and `piper-tts`, `kokoro-onnx`, `edge-tts` installed), from the project root:

```bash
python experiments/tts_model_comparison/compare_tts_models.py
```

Clips are named `<item>__<engine>.wav` (or `.mp3` for Edge TTS) so all 5 versions of each word or sentence appear side-by-side in alphabetical order. Open `experiments/tts_model_comparison/samples/index.html` directly in your browser for an interactive side-by-side comparison player (with sequential playback, speed controls, voice toggles, and ear-test voting).

## Test items (7 per voice, 35 clips total)

1. `01_word_thought` — `"thought"`
2. `02_word_comfortable` — `"comfortable"`
3. `03_word_thoroughly` — `"thoroughly"`
4. `04_easy_train` — `"I usually catch the early train to work."`
5. `05_medium_weather` — `"Although the weather was awful, we thoroughly enjoyed our weekend in Brighton."`
6. `06_medium_schedule` — `"Could you check the schedule to see whether the museum opens on Thursday afternoons?"`
7. `07_hard_pronunciation` — `"Many tourists find British pronunciation surprisingly difficult when words are spoken quickly."`

## Benchmark results (2026-12-21, Windows CPU, Python 3.14)

Times below exclude one-time weight downloads and measure cached runs on CPU:

| Option | Voice / Model | Disk weights | Model load | Avg word (3) | Avg sentence (4) | Min – Max clip time |
| --- | --- | --- | --- | --- | --- | --- |
| **A1** (Local ONNX) | Piper `en_GB-alba-medium` | 60.3 MB | 1.39 s | **0.15 s** | **0.31 s** | 0.11 s – 0.41 s |
| **A1** (Local ONNX) | Piper `en_GB-cori-high` | 108.9 MB | 2.45 s | **0.39 s** | **1.65 s** | 0.34 s – 2.34 s |
| **A2** (Local ONNX) | Kokoro-82M `bf_emma` (`en-gb`) | 337.4 MB | 2.35 s | **1.12 s** | **3.41 s** | 1.02 s – 4.20 s |
| **B** (Online free) | Edge TTS `en-GB-SoniaNeural` | 0 MB | 0.00 s | **1.09 s** | **1.11 s** | 0.99 s – 1.27 s |
| **C** (Cloud API) | OpenRouter `openai/gpt-audio-mini` (`alloy`) | 0 MB | 0.00 s | **2.40 s** | **7.57 s*** | 1.86 s – 22.50 s |

*\*OpenRouter sentence 05 stalled and required a 20 s timeout retry (22.50 s); non-stalled sentences took 2.43 s – 2.89 s.*

## Accent & reliability notes

- **A1 Piper `en_GB-alba-medium`**: Extremely fast (0.11–0.41 s), MIT licence, offline. Note that *Alba* is a **Scottish** English voice (rhotic `/ɚ/` in *afternoons*), not Southern British RP.
- **A1 Piper `en_GB-cori-high`**: Fast offline English voice (~0.4 s per word, ~1.6 s per sentence), non-rhotic *afternoons* (`/ɑː f t ə n uː n z/`).
- **A2 Kokoro-82M `bf_emma` (`en-gb`)**: Apache-2.0 licence, completely offline, natural prosody on full sentences (British `/ʃ/` in *schedule* `/ʃ ɛ d j uː l/`), ~1.1 s per word and ~2.2–4.2 s per sentence on CPU. **Important defect on isolated single words**: on bare `"thought"`, `bf_emma` hallucinated extra trailing sounds (`wav2vec2` heard `/θ oː t ɪ n iː/` instead of `/θ ɔː t/`, and `/ð ə θ oʊ t/` on `"thought."`); on isolated `"comfortable"` it clipped/distorted the ending (`wav2vec2` heard `/k ʌ m f t ə b ə/`, dropping `/l/`); and on isolated `"thoroughly"` it distorted initial `/θ/` (`/s t ʌ ɹ ə l i/`). Because Kokoro is trained on sentence-length context, it is unreliable for isolated single-word pronunciation examples.
- **B Edge TTS `en-GB-SoniaNeural`**: Zero local weights, steady ~1.0–1.3 s latency regardless of sentence length, clean `/θ oː t/` on isolated `"thought"`, and closest phonetic match to Britfone RP on clip 06 (*schedule* `/ʃ ɛ dʒ uː l/`, *afternoons* `/ɑː f t ə n uː n z/`). Caveat: requires internet on first uncached generation and relies on Microsoft's unofficial Edge read-aloud service.
- **C OpenRouter `openai/gpt-audio-mini`**: Slowest, costs API tokens per uncached generation, prone to occasional SSE stream stalls, distorted the vowel on isolated `"thought"` (`/θ oʊ t/`), and slipped into American `/sk/` on *schedule* (`/s k ɛ dʒ uː ə l/`) despite an explicit British RP system prompt.

## Decision

Use **B: Microsoft Edge TTS (`en-GB-SoniaNeural`)** via `edge-tts`, behind a small synthesizer interface with permanent local file caching under `data/` so each normalized word or phrase is generated at most once.

