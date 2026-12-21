"""The quick transcript shown while the tutor is still thinking. The model is always fake."""

import base64
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from open_english_teacher.main import create_app
from open_english_teacher.voice.transcription import WhisperSpokenTranscriber
from test_voice_api import _make_wav_b64

AUDIO = _make_wav_b64([2000, -2000, 1500])


class FakeSpokenTranscriber:
    def __init__(self, text: str = "Hello tutor", error: Exception | None = None) -> None:
        self.text = text
        self.error = error

    def transcribe(self, wav_bytes: bytes) -> str:
        if self.error:
            raise self.error
        return self.text


def _post(tmp_path: Path, transcriber: FakeSpokenTranscriber) -> dict:
    app = create_app(data_dir=tmp_path, spoken_transcriber=transcriber)
    response = TestClient(app).post("/api/voice/transcribe", json={"audio_base64": AUDIO})
    assert response.status_code == 200
    return response.json()


def test_voice_transcribe_when_speech_heard_returns_the_words(tmp_path: Path) -> None:
    # Arrange
    transcriber = FakeSpokenTranscriber("Hello tutor")

    # Act
    payload = _post(tmp_path, transcriber)

    # Assert
    assert payload == {"transcript": "Hello tutor"}


def test_voice_transcribe_when_model_fails_returns_no_transcript(tmp_path: Path) -> None:
    # Arrange
    transcriber = FakeSpokenTranscriber(error=RuntimeError("offline"))

    # Act
    payload = _post(tmp_path, transcriber)

    # Assert
    assert payload == {"transcript": None}


class FakeWhisper:
    def __init__(self, *texts: str) -> None:
        self.texts = texts
        self.sample_counts: list[int] = []

    def transcribe(self, audio, **kwargs):
        self.sample_counts.append(len(audio))
        return (SimpleNamespace(text=text) for text in self.texts), None


def test_whisper_transcriber_when_two_segments_heard_joins_them() -> None:
    # Arrange
    pytest.importorskip("numpy")  # installed only with requirements-phonetic.txt
    model = FakeWhisper(" Hello tutor.", " How are you?")
    transcriber = WhisperSpokenTranscriber(load_model=lambda: model)

    # Act
    text = transcriber.transcribe(base64.b64decode(AUDIO))

    # Assert
    assert text == "Hello tutor. How are you?"
    assert model.sample_counts == [3]
