"""TDD tests for background model warmup status, logging, and progressive voice streaming."""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path

import httpx
import openai
import pytest
from fastapi.testclient import TestClient

from open_english_teacher.agent import build_tutor_graph
from open_english_teacher.main import create_app
from open_english_teacher.pronunciation import PronunciationChecker
from open_english_teacher.voice.transcription import WhisperSpokenTranscriber
from pronunciation_fakes import FakeRecognizer, FakeTranscriber, make_dictionary
from test_voice_api import RecordingFakeChatModel, _make_wav_b64

AUDIO = _make_wav_b64([2000, -2000, 1500])


class _WarmupTrackingChecker(PronunciationChecker):
    def __init__(self, tmp_path: Path, started: threading.Event, release: threading.Event) -> None:
        dictionary = make_dictionary(tmp_path)
        super().__init__(
            recognizer=FakeRecognizer("ʃ iː p ɪ z b ɪ ɡ"),
            transcriber=FakeTranscriber("Ship is big"),
            load_dictionary=lambda: dictionary,
        )
        self._started = started
        self._release = release

    def warmup(self) -> None:
        self._started.set()
        self._release.wait(timeout=5.0)
        super().warmup()


def test_warmup_tracker_when_running_and_finished_reports_step_then_ready(
    tmp_path: Path,
) -> None:
    # Arrange
    started = threading.Event()
    release = threading.Event()
    checker = _WarmupTrackingChecker(tmp_path, started, release)
    app = create_app(
        data_dir=tmp_path,
        pronunciation_checker=checker,
        warmup_models=True,
    )

    # Act & Assert
    with TestClient(app) as client:
        assert started.wait(timeout=5.0)
        loading_resp = client.get("/api/status/models")
        assert loading_resp.status_code == 200
        assert loading_resp.json()["loading"] is True
        assert loading_resp.json()["step"]

        release.set()
        for _ in range(100):
            ready_resp = client.get("/api/status/models")
            if not ready_resp.json()["loading"]:
                break
        assert ready_resp.status_code == 200
        assert ready_resp.json() == {"loading": False, "step": None}


def test_pronunciation_and_whisper_warmup_when_called_logs_info_start_and_ready(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    dictionary = make_dictionary(tmp_path)

    class _WarmupRecognizer(FakeRecognizer):
        def __init__(self) -> None:
            super().__init__("ʃ ɪ p")
            self.warmed = False

        def warmup(self) -> None:
            self.warmed = True

    recognizer = _WarmupRecognizer()
    checker = PronunciationChecker(
        recognizer=recognizer,
        transcriber=FakeTranscriber("Ship"),
        load_dictionary=lambda: dictionary,
    )
    transcriber = WhisperSpokenTranscriber(load_model=lambda: object())

    # Act
    with caplog.at_level(logging.INFO, logger="open_english_teacher"):
        checker.warmup()
        transcriber.warmup()

    # Assert
    assert recognizer.warmed is True
    joined = "\n".join(record.getMessage() for record in caplog.records)
    assert "Britfone dictionary" in joined
    assert "Whisper" in joined
    assert "ready" in joined.lower()


def test_voice_chat_when_stream_true_emits_saved_scored_then_reply_ndjson(
    tmp_path: Path,
) -> None:
    # Arrange
    dictionary = make_dictionary(tmp_path)
    checker = PronunciationChecker(
        recognizer=FakeRecognizer("ʃ iː p ɪ z b ɪ ɡ"),
        transcriber=FakeTranscriber("Ship is big"),
        load_dictionary=lambda: dictionary,
    )
    model = RecordingFakeChatModel(
        response_content=(
            'Transcript: "Ship is big"\n\nWatch the vowel in ship.\n\nExamples: ["ship"]'
        )
    )
    app = create_app(
        tutor_graph=build_tutor_graph(model=model),
        data_dir=tmp_path,
        pronunciation_checker=checker,
    )
    client = TestClient(app)

    # Act
    response = client.post(
        "/api/voice/chat",
        json={"audio_base64": AUDIO, "stream": True},
    )

    # Assert
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")
    events = [json.loads(line) for line in response.text.splitlines() if line.strip()]
    assert [event["type"] for event in events] == ["saved", "scored", "reply"]
    assert events[0]["audio_path"].startswith("audio/")
    assert events[1]["pronunciation_status"] == "checked"
    assert events[1]["words"][0]["word"] == "ship"
    assert events[1]["words"][0]["wrong"] is True
    assert events[2]["reply"] == "Watch the vowel in ship."
    assert events[2]["transcript"] == "Ship is big"
    assert events[2]["examples"] == ["ship"]


def test_voice_chat_when_stream_true_and_tutor_fails_emits_error_ndjson(
    tmp_path: Path,
) -> None:
    # Arrange
    request = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")
    upstream_error = openai.APIConnectionError(request=request)
    model = RecordingFakeChatModel(error_to_raise=upstream_error)
    app = create_app(
        tutor_graph=build_tutor_graph(model=model),
        data_dir=tmp_path,
    )
    client = TestClient(app)

    # Act
    response = client.post(
        "/api/voice/chat",
        json={"audio_base64": AUDIO, "stream": True},
    )

    # Assert
    assert response.status_code == 200
    events = [json.loads(line) for line in response.text.splitlines() if line.strip()]
    assert [event["type"] for event in events] == ["saved", "scored", "error"]
    assert events[2]["status"] == 502
    assert events[2]["detail"]["message"]
    assert events[2]["detail"]["tip"]
