# Voice input

You speak to the tutor, it writes down what it heard, answers, and remembers it for the rest of the chat.

## Using it

1. Start the backend and the frontend (see [`README.md`](../README.md)) with `OPENROUTER_API_KEY` in `.env`.
2. Click the microphone button. The first time, allow microphone access in the browser.
3. Speak, then click the button again to send. Recording also stops after 30 seconds of silence.

Your message appears as `🎤 Voice message`, then as `🎤` followed by what was heard, usually while the tutor is still thinking. That quick transcript is made on your computer by Whisper `small` (`POST /api/voice/transcribe`, `voice/transcription.py`; download it with `scripts/download_phonetic_assets.py`). The one in the tutor's reply replaces it, so the two may differ slightly.

## How a spoken turn travels

| Step | Where | What happens |
| --- | --- | --- |
| 1 | `frontend/src/audio/useVoiceRecorder.ts` | Records from the microphone |
| 2 | `frontend/src/audio/wavEncoder.ts` | Trims silence and encodes 16-bit mono WAV |
| 3 | `frontend/src/api/voice.ts` | Sends the WAV as base64, with the chat so far |
| 4 | `api/routes_voice.py` | Decodes it, trims silence again, saves it to `data/audio/` |
| 5 | `voice/messages.py` | Adds `prompts/voice_turn.md` and the audio to one message |
| 6 | `agent/graph.py` | Sends the conversation to `google/gemini-3.8-flash` on OpenRouter |
| 7 | `api/routes_voice.py` | Logs the call and saves both sides of the turn to the chat |

Backend paths are relative to `src/open_english_teacher/`. The recording keeps the browser's sample rate.

The model writes the transcript as the first line of its reply. The API moves it into your message, which is how later turns know what you said. The audio itself is sent only once.

## API: `POST /api/voice/chat`

Request:

```json
{ "audio_base64": "…", "messages": [{ "role": "assistant", "content": "…" }], "session_id": 1 }
```

`messages` and `session_id` are optional. Without `session_id`, the turn is not saved to a chat.

Response:

```json
{ "reply": "…", "transcript": "…", "audio_path": "audio/<time>_<id>.wav", "model": "google/gemini-3.8-flash" }
```

Errors come as `{ "detail": { "message": "…", "tip": "…" } }`:

| Status | Cause |
| --- | --- |
| 400 | Not valid base64, not a 16-bit PCM WAV, or silent |
| 401 | OpenRouter rejected the key |
| 429 | Rate limit or quota reached |
| 502 | OpenRouter failed or could not be reached |
| 503 | `OPENROUTER_API_KEY` is missing |

## What is stored

- The trimmed recording, in `data/audio/`.
- The chat text, in `data/sessions/session_<id>.jsonl`.
- The action and the model call, in `data/logs/`. These hold the audio's path, not the audio.

Deleting a chat removes its transcript file but **not** its recordings.

## Testing

### Automated tests

They use a fake model, so they need no key and cost nothing.

| File | What it covers |
| --- | --- |
| `tests/test_voice_speech.py` | With real speech audio: trimming keeps every spoken sample, the model and the disk get the same audio, a later text turn carries the transcript |
| `tests/test_voice_api.py` | The endpoint, its errors and chat history |
| `tests/test_wav_audio.py`, `tests/test_voice_storage.py` | WAV checks, trimming and saving |
| `frontend/src/audio/speechFixture.test.ts` | The recorder's trimming and WAV encoding on the same speech |
| `frontend/src/audio/*.test.ts`, `VoiceRecordButton.test.tsx`, `App.test.tsx` | Recorder, button and chat screen |

```bash
pytest tests/test_voice_speech.py -v
cd frontend && npm test
```

### Live check with the real model

```bash
python scripts/smoke_voice.py
```

It sends the test speech to OpenRouter, then asks which city was mentioned. It exits with an error unless both replies name Edinburgh. It uses your key and a little credit, takes some seconds, and is never run by `pytest` or CI. It writes to a temporary folder, not to `data/`.

### The test speech

`tests/fixtures/speech/hello_teacher.wav` is 7.5 seconds of computer-generated speech (16 kHz, 16-bit, mono), made with the Windows built-in voice. The sentence is original:

> Hello teacher. Last summer I visited Edinburgh, and I would like to practise a sentence about travelling.

`.gitignore` blocks audio files, with an exception for this folder. Put only generated speech of original sentences there: no recordings of people and no exam material.

To make it again (Windows PowerShell, from the project folder):

```powershell
Add-Type -AssemblyName System.Speech
$tts = New-Object System.Speech.Synthesis.SpeechSynthesizer
$format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$tts.SetOutputToWaveFile("$PWD\tests\fixtures\speech\hello_teacher.wav", $format)
$tts.Speak("Hello teacher. Last summer I visited Edinburgh, and I would like to practise a sentence about travelling.")
$tts.Dispose()
```

The voice installed on your computer may differ, so the new file may not be identical.

### Results on 21 December 2026

- Real model: the speech was transcribed correctly in each run, and Edinburgh was remembered on the next turn. A spoken turn took about 6 to 9 seconds.
- Browser: recording, sending and the reply worked, with the generated speech fed in place of the microphone.
- Not tested: a physical microphone and a human voice.

## Known limits

- **No pronunciation score.** Comments on your pronunciation are the chat model's impression and can contradict each other for the same audio. Phoneme scoring is not built yet.
- **American spelling in transcripts.** The model has written "practice" (verb) and "traveling".
- **Speed.** The times above are well over 3 seconds.
- **Replies are text only.** The tutor does not speak.

## Replaying a recording

Each voice message has a **Replay** button. It calls `GET /api/voice/recordings/{filename}`, which returns the stored, silence-trimmed WAV from `data/audio/`. Only file names the app generates are accepted. The chat history keeps each recording's `audio_path`, so replay also works on earlier chats. Voice messages saved before this feature have no button.
