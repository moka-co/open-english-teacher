# Code guide

What each section of the project does and what you will find in it.

## Map

```
src/open_english_teacher/   Python backend
  main.py                   builds the FastAPI app and connects the pieces
  api/                      HTTP endpoints
  agent/                    the LangGraph tutor and tools
  practice/                 B2 sentence generation, 3-try tracking and review
  sessions/                 chats and their history
  voice/                    recorded audio
  logging/                  event logs and active-time calculation
  llm.py                    OpenRouter client
  prompts.py                loads the Markdown prompts
  config.py                 central MVP settings and B2 theme loader
  db.py                     SQLite schema
  words.py                  per-word pronunciation progress and session counters
frontend/src/               React interface
prompts/                    text of the tutor's instructions
plans/                      B2 First theme list
scripts/                    command-line helpers
experiments/                manual trials, not part of the app
tests/                      backend tests
knowledge-base/             notes on the Cambridge B2 First exam
data/                       local database, chats and logs (not in git)
```

## How a chat message travels

1. `ChatComposer` hands the text to `App.tsx`.
2. `api/chat.ts` sends the conversation to `POST /api/chat`.
3. `api/routes_chat.py` logs the action and runs the graph in `agent/graph.py`.
4. The graph adds the system prompt from `prompts/` and calls the model set up in `llm.py`.
5. The route logs the model call, saves both messages through `sessions/`, and returns the reply.
6. `ChatThread` shows the reply.

A spoken message takes a similar path: `audio/useVoiceRecorder.ts` records it, `api/voice.ts` sends it to `POST /api/voice/chat`, and `api/routes_voice.py` trims and stores the audio before sending it to the same graph.

## Backend: `src/open_english_teacher/`

### `main.py`

`create_app()` creates the FastAPI app, sets the CORS rules for the Vite dev server, creates the event logger and session store, and registers the routers. The graph is built on the first request that needs it, so the server starts without an API key. Tests pass in their own graph and data folder here.

### `api/`: HTTP endpoints

| File | What is in it |
| --- | --- |
| `routes_auth.py` | `GET /api/auth/status`, `POST /api/auth/{setup,unlock,reset-pin,lock}`, `GET/PATCH /api/user/settings`, `POST /api/user/delete-data` |
| `routes_chat.py` | `GET /api/practice/options`, `POST /api/chat` (one conversation turn) and `POST /api/session/start` (opening greeting from the tutor) |
| `routes_voice.py` | `POST /api/voice/chat`, one spoken turn, and `POST /api/voice/transcribe`, its quick transcript |
| `routes_sessions.py` | `GET /api/sessions/current`, `POST /api/sessions/{id}/activate`, `POST /api/sessions/clear`, `DELETE /api/sessions/{id}`, `DELETE /api/sessions` |
| `routes_events.py` | `POST /api/events/action`, which records something the user did in the interface |
| `routes_status.py` | `GET /health` and `GET /api/status` (is the API key configured?) |
| `schemas.py` | Request and response models |
| `errors.py` | Converts messages for LangChain, reads the model's reply, and turns OpenRouter errors into a message plus a tip |

### `voice/`: recorded audio

`transcription.py` makes the quick transcript with a local Whisper model.

| File | What is in it |
| --- | --- |
| `wav_audio.py` | Checks the WAV file and trims silence from both ends |
| `storage.py` | Saves recordings to `data/audio/` |
| `messages.py` | Builds the audio message sent to the model |

The chat history keeps a spoken turn as `🎤` followed by the transcript, or `🎤 Voice message` if there is none. Details, API and testing: [`VOICE_INPUT.md`](VOICE_INPUT.md).

### `sessions/`: chats and history

A "session" is one chat.

| File | What is in it |
| --- | --- |
| `repository.py` | `SessionStore`: creates, resumes, clears and deletes chats, saves and reads messages, and names each chat |
| `models.py` | Data models for a session row, a sidebar entry, a message and the API payload |

- The session's row (times, counters) is in SQLite. Its messages are in `data/sessions/session_<id>.jsonl`.
- The open chat is the one with no `ended_at`. It is resumed when you reopen the app.
- A chat's name is its start date and time in this computer's time zone, for example `21 Dec, 18:07`. It is worked out from `started_at`, not stored.
- A default user row is created if there is none; once the user completes first-time setup (`POST /api/auth/setup`), `users.py` stores a PBKDF2-SHA256 `pin_hash`, `native_language` (`italian` or `generic`), and `keep_data` (`1`/`0`), and `require_pin_unlock` in `main.py` gates `/api/*` behind an `oet_session` cookie (with `RESET_PIN` in `.env` for PIN recovery).

### `logging/`: what happened, and for how long

This is the project's own package, not Python's `logging` module.

| File | What is in it |
| --- | --- |
| `events.py` | Event models: `user-action`, `agent-call`, `word-performance` |
| `writer.py` | `EventLogger`: appends each event to a file in `data/logs/`, and to the chat's own file when it has a session id |
| `activity.py` | `compute_active_minutes`: adds up the gaps between user actions, ignoring gaps over 3 minutes |

A `word-performance` event is recorded for each spoken turn that could be scored.

### `agent/`: the tutor

`graph.py` holds the LangGraph tutor graph (`tutor` node plus a `ToolNode` for `tools.py`). `tools.py` exposes `generate_exercise_phrase`, binding the active session and any UI-selected topic/difficulty via `ContextVar`.

### `practice/`: structured exercises

| File | What is in it |
| --- | --- |
| `models.py` | `SentenceRecord`, `AttemptOutcome`, `FullAttemptScore`, `MAX_SENTENCE_TRIES` (3), `MAX_TRY_3_WRONG_RATIO` (0.25), `FIRST_REVIEW_HOURS` (24) |
| `repository.py` | `SentenceStore`: SQLite `sentences` CRUD, recent-sentence lookup, learned counts, full-attempt history, and review scheduling |
| `service.py` | `PracticeService`, `LLMSentenceGenerator`, `resolve_topic`, `select_next_topic`, `select_next_difficulty`, and best-of-3 full-reading evaluation (Tries 1–2 require 0 wrong words; Try 3 passes when the best full reading has at most 25% red checked words; partial readings never consume a try) |

### `pronunciation/`: how each word sounded

For every spoken turn, before the tutor answers: the phoneme model (`wav2vec2`) says which sounds are in the recording, Gemini writes the words the student meant, and the two are compared with the British dictionary. The tutor gets one verdict per word, and may only judge pronunciation from it.

| File | What is in it |
| --- | --- |
| `checker.py` | Runs the steps and writes the block-scoped report sent to the tutor. If anything is missing or fails, the check is "not available" and a warning is logged |
| `blocks.py` | Groups wrong words into non-overlapping correction blocks of at most 3 (thirds distance rule and `<= 6` short-sentence exception) |
| `recognizer.py` | The `wav2vec2` model. Needs `requirements-phonetic.txt` and the downloaded weights |
| `llm_steps.py` | Gemini: transcribes the intended words |
| `dictionary.py` | Reads Britfone from `data/dictionary/` |
| `phonemes.py` | Converts Britfone and model symbols to one notation |
| `soft_choices.py` | Declarative soft-probability fallback rules (`SoftChoiceRule`, `DEFAULT_SOFT_CHOICE_RULES`) for close runner-up sounds in `wav2vec2` |
| `scoring.py` | Error of a word = wrong phonemes / phonemes of the word. Wrong if above 0.25. The sounds are split between the words locally, choosing the split with the fewest errors |

#### Adding a soft-probability exception

- Use `HEARD_EQUIVALENTS` in `phonemes.py` for unconditional symbol equivalences (when one symbol always counts as another).
- Use `DEFAULT_SOFT_CHOICE_RULES` in `soft_choices.py` when `wav2vec2` frequently ranks a valid British target phoneme as a close runner-up behind another sound.
- During CTC decoding (`decode_ctc`), if the target phoneme's frame probability reaches `min_share * peak_best`, the symbol becomes `"<winner>|<target>"`. `scoring.py` accepts any choice in the pipe-separated list, renders accepted choices in British dictionary symbols in `heard`, and preserves `"<winner>|<target>"` in `model_heard` for logs.
- Before adding a rule, check real `wav2vec2` output with `experiments/try_phonetic_model.py`, then append a `SoftChoiceRule` to `DEFAULT_SOFT_CHOICE_RULES`:

```python
SoftChoiceRule(
    phoneme="ɒ",
    min_share=0.5,
    when_winner="vowel",  # "vowel", "consonant", "any", or frozenset({"d", "v"})
    reason="Why wav2vec2 confuses this sound and how it was verified.",
)
```

### `llm.py`, `prompts.py`, `config.py`, `db.py`

- `llm.py`: reads `OPENROUTER_API_KEY` from the environment or `.env` and creates the model client (`google/gemini-3.8-flash`, low reasoning effort).
- `prompts.py`: loads a file from `prompts/` and fills placeholders such as `{level}`.
- `config.py`: central MVP settings (`Settings`, `DifficultySplit`, `DEFAULT_WRONG_WORD_THRESHOLD`) and `load_themes()` for `plans/b2_themes.json`.
- `db.py`: the four tables, `users`, `words`, `sessions` and `sentences`. `words` is populated when recordings are scored (`words.py`).
- `users.py`: `UserStore`, PBKDF2-SHA256 PIN hashing/verification, and `AuthSessionManager`.
- `words.py`: `WordStore` and `transition_word_status()` track per-word status (`unseen`, `learned`, `wrong`, `corrected`), `times_wrong`, and session counters (`new_words_learned`, `words_corrected`).

## Frontend: `frontend/src/`

| File | What is in it |
| --- | --- |
| `App.tsx` | The page and its state: messages, chat list, errors, and the `/clear` command |
| `components/OnboardingScreen.tsx` | First-time setup screen for PIN, native language, and data retention |
| `components/PinUnlockScreen.tsx` | PIN unlock screen and `.env` `RESET_PIN` recovery form |
| `components/Sidebar.tsx` | New session button, navigation, chat history and delete buttons |
| `components/ChatThread.tsx` | The list of messages, the waiting indicator, scored-word strips and errors |
| `components/ScoredWordsStrip.tsx` | Highlights the active correction block in grey with its wrong words in soft red (no green) |
| `components/ChatComposer.tsx` | Topic/difficulty selectors and the text box. Enter sends, Shift+Enter adds a line |
| `components/VoiceRecordButton.tsx` | Starts and stops a recording |
| `audio/` | Records from the microphone and encodes WAV. Stops after 30 seconds of silence |
| `components/MarkdownMessage.tsx` | Formatting for the tutor's replies |
| `api/auth.ts` | Auth status, setup, unlock, reset-pin, lock, user settings, and delete-my-data requests |
| `api/chat.ts` | Sends messages to the tutor |
| `api/voice.ts` | Sends a recording to the tutor |
| `api/sessions.ts` | Loads, switches, clears and deletes chats |
| `api/events.ts` | Sends user actions to be logged. A failure here is ignored |
| `App.test.tsx`, `test/setup.ts` | Frontend tests and their setup |

Review is implemented via `ReviewScreen.tsx` and `api/review.ts` (backed by `api/routes_review.py`), and Statistics is implemented via `StatisticsScreen.tsx`, `LastSessionBanner.tsx`, and `api/statistics.ts` (backed by `GET /api/statistics` in `api/routes_statistics.py`).

## Everything else

- `prompts/`: edit these to change how the tutor behaves. `voice_turn.md` covers spoken turns. The system prompts are read when the graph is built, so restart the backend after editing them.
- `scripts/first_setup.py`: first installation. Creates `.venv`, installs all packages, downloads the phoneme and Whisper models, creates the database and `.env`. `--dry-run` only prints the steps.
- `scripts/init_db.py`: creates `data/app.db` with empty tables.
- `scripts/smoke_voice.py`: sends the test speech to the real model. Run by hand only.
- `tests/`: one file per area, named `test_<area>.py`. They use fake models and never call OpenRouter.
- `.github/workflows/ci.yml`: runs the lint, test and build checks on each push and pull request.

## `experiments/`: manual trials

Run by hand only. The app, the tests and CI do not use them.

### `try_phonetic_model.py`

Tries the phoneme model (`facebook/wav2vec2-xlsr-53-espeak-cv-ft`) on speech from an AI British voice (`en-GB-SoniaNeural`, through `edge-tts`) and prints, for each clip, the text spoken and the phonemes heard. By default it says four contrast pairs: think/sink, ship/sheep, three/tree and high/hah.

It needs `ffmpeg` on `PATH` and packages that are not in the project's requirements. With `.venv` active:

```bash
pip install torch "transformers>=4.48,<6" edge-tts
python experiments/try_phonetic_model.py
python experiments/try_phonetic_model.py think "I think so"
```

- The first run downloads the model, about 1.3 GB, to the Hugging Face cache.
- The voice is an online service, so it needs a connection and the text is sent to Microsoft.
- The clips are saved in `data/try_phonetic/` (not in git). The next run overwrites them.
- It only shows what the model heard. The scoring against the British dictionary is in the app (`pronunciation/`).

### `whisper_model_comparison/`

`compare_whisper_models.py` times Whisper models on your recordings and prints what each one heard. Its `README.md` records the result behind the choice of `small`.

## Not built yet

All primary sidebar sections (Home, Review, and Statistics) are implemented.

See `README.md` for how to run the project and `AGENTS.md` for the working rules.
