"""API tests for practice screen options, selector preferences, and persisted word scores."""

from __future__ import annotations

import base64
import io
import wave
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from open_english_teacher.config import Settings
from open_english_teacher.main import create_app
from open_english_teacher.practice import SentenceStore
from open_english_teacher.pronunciation import PronunciationReport, WordScore


class _FakeToolCallingChatModel(BaseChatModel):
    """Fake tool-calling model that invokes generate_exercise_phrase with empty args."""

    model_name: str = "fake/tool-model"

    @property
    def _llm_type(self) -> str:
        return "fake-tool-calling"

    def bind_tools(self, tools: Any, **kwargs: Any) -> _FakeToolCallingChatModel:
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        if any(isinstance(msg, ToolMessage) for msg in messages):
            return ChatResult(
                generations=[ChatGeneration(message=AIMessage(content="Read this sentence."))]
            )
        return ChatResult(
            generations=[
                ChatGeneration(
                    message=AIMessage(
                        content="",
                        tool_calls=[
                            {
                                "id": "call_1",
                                "name": "generate_exercise_phrase",
                                "args": {},
                            }
                        ],
                    )
                )
            ]
        )


class _FakeSimpleChatModel(BaseChatModel):
    """Fake chat model returning a fixed reply."""

    @property
    def _llm_type(self) -> str:
        return "fake-simple"

    def bind_tools(self, tools: Any, **kwargs: Any) -> _FakeSimpleChatModel:
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content="Good effort!"))])


class _FakeSentenceGenerator:
    """Fake SentenceGenerator returning deterministic British English sentences."""

    def generate(self, *, topic: str, difficulty: str, level: str, **kwargs: Any) -> str:
        return f"Practice sentence for {topic} at {difficulty} ({level})."


def _make_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\x00\x20" * 1600)
    return buf.getvalue()


class _FakePronunciationChecker:
    """Fake PronunciationChecker returning a fixed report with one wrong word."""

    def check(
        self,
        wav_bytes: bytes,
        tutor_message: str | None = None,
        sentence: str | None = None,
    ) -> PronunciationReport:
        return PronunciationReport(
            status="checked",
            transcript="Ship is big",
            words=[
                WordScore(word="Ship", error=0.8, wrong=True, expected="ʃɪp", heard="ʃiːp"),
                WordScore(word="is", error=0.0, wrong=False, expected="ɪz", heard="ɪz"),
                WordScore(word="big", error=0.0, wrong=False, expected="bɪɡ", heard="bɪɡ"),
            ],
        )


def test_practice_options_endpoint_when_called_returns_fourteen_b2_themes_and_difficulties(
    tmp_path: Path,
) -> None:
    # Arrange
    app = create_app(data_dir=tmp_path, settings=Settings())
    client = TestClient(app)

    # Act
    response = client.get("/api/practice/options")

    # Assert
    assert response.status_code == 200, response.text
    payload = response.json()
    assert len(payload["themes"]) == 14
    assert "travel and holidays" in payload["themes"]
    assert payload["difficulties"] == ["easy", "medium", "hard"]


def test_chat_endpoint_when_topic_and_difficulty_selected_uses_selected_preferences_in_tool(
    tmp_path: Path,
) -> None:
    # Arrange
    app = create_app(
        data_dir=tmp_path,
        settings=Settings(data_dir=tmp_path, openrouter_api_key="test-key"),
        tutor_model=_FakeToolCallingChatModel(),
        sentence_generator=_FakeSentenceGenerator(),
    )
    client = TestClient(app)
    session_id = client.get("/api/sessions/current").json()["session"]["id"]

    # Act
    response = client.post(
        "/api/chat",
        json={
            "session_id": session_id,
            "topic": "sport",
            "difficulty": "hard",
            "messages": [{"role": "user", "content": "Give me a sentence"}],
        },
    )

    # Assert
    assert response.status_code == 200, response.text
    row = SentenceStore(data_dir=tmp_path).get_active_sentence(session_id)
    assert row is not None
    assert row.topic == "sport"
    assert row.difficulty == "hard"


def test_chat_endpoint_when_invalid_topic_selected_returns_bad_request_with_tip(
    tmp_path: Path,
) -> None:
    # Arrange
    app = create_app(
        data_dir=tmp_path,
        settings=Settings(data_dir=tmp_path, openrouter_api_key="test-key"),
        tutor_model=_FakeSimpleChatModel(),
    )
    client = TestClient(app)

    # Act
    response = client.post(
        "/api/chat",
        json={
            "topic": "astrology",
            "messages": [{"role": "user", "content": "Give me a sentence"}],
        },
    )

    # Assert
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "message" in detail
    assert "tip" in detail


def test_voice_chat_when_scored_persists_word_scores_in_session_history(
    tmp_path: Path,
) -> None:
    # Arrange
    app = create_app(
        data_dir=tmp_path,
        settings=Settings(data_dir=tmp_path, openrouter_api_key="test-key"),
        tutor_model=_FakeSimpleChatModel(),
        pronunciation_checker=_FakePronunciationChecker(),
    )
    client = TestClient(app)
    session_id = client.get("/api/sessions/current").json()["session"]["id"]
    audio_b64 = base64.b64encode(_make_wav_bytes()).decode("ascii")

    # Act
    voice_response = client.post(
        "/api/voice/chat",
        json={
            "session_id": session_id,
            "audio_base64": audio_b64,
            "messages": [],
        },
    )
    session_response = client.get("/api/sessions/current")

    # Assert
    assert voice_response.status_code == 200, voice_response.text
    assert session_response.status_code == 200
    messages = session_response.json()["messages"]
    assert len(messages) >= 1
    words = messages[0]["words"]
    assert [w["word"] for w in words] == ["Ship", "is", "big"]
    assert words[0]["wrong"] is True
    assert words[2]["wrong"] is False
