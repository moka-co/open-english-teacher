import base64
import io
import struct
import wave
from pathlib import Path
from typing import Any

import httpx
import openai
from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from open_english_teacher.agent import build_tutor_graph
from open_english_teacher.main import create_app


class RecordingFakeChatModel(BaseChatModel):
    """Fake chat model that records received messages for inspection."""

    response_content: Any = 'Transcript: "Hello tutor"\n\nGreat effort!'
    error_to_raise: Exception | None = None
    recorded_messages: list[list[BaseMessage]] = []

    @property
    def _llm_type(self) -> str:
        return "recording-fake-chat-model"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.recorded_messages.append(list(messages))
        if self.error_to_raise is not None:
            raise self.error_to_raise
        return ChatResult(
            generations=[ChatGeneration(message=AIMessage(content=self.response_content))]
        )


def _make_wav_b64(samples: list[int], sample_rate: int = 16000) -> str:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return base64.b64encode(buf.getvalue()).decode("ascii")


def test_voice_chat_endpoint_when_valid_wav_base64_sent_saves_audio_and_returns_reply(
    tmp_path: Path,
) -> None:
    # Arrange
    fake_model = RecordingFakeChatModel()
    graph = build_tutor_graph(model=fake_model)
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))
    audio_b64 = _make_wav_b64([0] * 100 + [2000, -2500, 3000] + [0] * 100)

    # Act
    response = client.post("/api/voice/chat", json={"audio_base64": audio_b64})

    # Assert
    assert response.status_code == 200
    payload = response.json()
    assert payload["transcript"] == "Hello tutor"
    assert payload["reply"] == "Great effort!"
    assert payload["model"] == "google/gemini-3.8-flash"
    assert payload["audio_path"].startswith("audio/")
    assert payload["audio_path"].endswith(".wav")
    assert (tmp_path / payload["audio_path"]).is_file()

    assert len(fake_model.recorded_messages) == 1
    sent_messages = fake_model.recorded_messages[0]
    last_human = sent_messages[-1]
    assert isinstance(last_human, HumanMessage)
    assert isinstance(last_human.content, list)
    audio_block = last_human.content[1]
    assert audio_block["type"] in {"input_audio", "audio"}
    if audio_block["type"] == "input_audio":
        assert audio_block["input_audio"]["format"] == "wav"
    else:
        assert audio_block["mime_type"] == "audio/wav"


def test_voice_chat_endpoint_when_prior_messages_included_passes_history_and_audio(
    tmp_path: Path,
) -> None:
    # Arrange
    fake_model = RecordingFakeChatModel()
    graph = build_tutor_graph(model=fake_model)
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))
    audio_b64 = _make_wav_b64([1800, -2000, 2200])

    # Act
    response = client.post(
        "/api/voice/chat",
        json={
            "audio_base64": audio_b64,
            "messages": [
                {"role": "assistant", "content": "Say: 'Although it rained.'"},
                {"role": "user", "content": "Let me try."},
            ],
        },
    )

    # Assert
    assert response.status_code == 200
    sent_messages = fake_model.recorded_messages[0]
    # SystemMessage + 2 history messages + 1 audio HumanMessage
    assert len(sent_messages) == 4
    assert sent_messages[1].content == "Say: 'Although it rained.'"
    assert sent_messages[2].content == "Let me try."
    assert isinstance(sent_messages[3].content, list)


def test_voice_chat_endpoint_when_invalid_base64_returns_bad_request_with_tip(
    tmp_path: Path,
) -> None:
    # Arrange
    graph = build_tutor_graph(model=RecordingFakeChatModel())
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))

    # Act
    response = client.post("/api/voice/chat", json={"audio_base64": "!!!not-base64!!!"})

    # Assert
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["message"]
    assert detail["tip"]


def test_voice_chat_endpoint_when_silent_wav_returns_bad_request_with_tip(
    tmp_path: Path,
) -> None:
    # Arrange
    graph = build_tutor_graph(model=RecordingFakeChatModel())
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))
    silent_b64 = _make_wav_b64([0] * 400)

    # Act
    response = client.post("/api/voice/chat", json={"audio_base64": silent_b64})

    # Assert
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "silent" in detail["message"].lower()
    assert detail["tip"]


def test_voice_chat_endpoint_when_upstream_fails_returns_bad_gateway_with_tip(
    tmp_path: Path,
) -> None:
    # Arrange
    request = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")
    upstream_error = openai.APIConnectionError(request=request)
    graph = build_tutor_graph(model=RecordingFakeChatModel(error_to_raise=upstream_error))
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))
    audio_b64 = _make_wav_b64([2000, -2000, 1500])

    # Act
    response = client.post("/api/voice/chat", json={"audio_base64": audio_b64})

    # Assert
    assert response.status_code == 502
    detail = response.json()["detail"]
    assert detail["message"]
    assert detail["tip"]


def test_voice_chat_endpoint_when_session_id_sent_saves_turn_in_chat_history(
    tmp_path: Path,
) -> None:
    # Arrange
    graph = build_tutor_graph(model=RecordingFakeChatModel())
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))
    session_id = client.get("/api/sessions/current").json()["session"]["id"]
    audio_b64 = _make_wav_b64([2000, -2000, 1500])

    # Act
    client.post("/api/voice/chat", json={"audio_base64": audio_b64, "session_id": session_id})
    resumed = client.get("/api/sessions/current").json()

    # Assert
    assert resumed["messages"] == [
        {
            "role": "user",
            "content": "\U0001f3a4 Hello tutor",
            "audio_path": resumed["messages"][0]["audio_path"],
        },
        {"role": "assistant", "content": "Great effort!"},
    ]
    agent_log = (tmp_path / "logs" / "agent_calls.jsonl").read_text(encoding="utf-8")
    assert audio_b64 not in agent_log
    assert str(session_id) in agent_log


def test_voice_chat_endpoint_when_reply_has_no_transcript_keeps_placeholder(
    tmp_path: Path,
) -> None:
    # Arrange
    model = RecordingFakeChatModel(response_content="Great effort!")
    client = TestClient(create_app(tutor_graph=build_tutor_graph(model=model), data_dir=tmp_path))
    session_id = client.get("/api/sessions/current").json()["session"]["id"]
    audio_b64 = _make_wav_b64([2000, -2000, 1500])

    # Act
    response = client.post(
        "/api/voice/chat", json={"audio_base64": audio_b64, "session_id": session_id}
    )
    resumed = client.get("/api/sessions/current").json()

    # Assert
    assert response.json()["transcript"] is None
    assert response.json()["reply"] == "Great effort!"
    assert resumed["messages"][0]["content"] == "\U0001f3a4 Voice message"
