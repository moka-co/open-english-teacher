"""Voice turns driven by computer-generated speech (see docs/VOICE_INPUT.md).

The model is always fake: these tests cover what happens to the audio and the chat,
not whether a real model understands it. `scripts/smoke_voice.py` checks that.
"""

import base64
import io
import struct
import wave
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from open_english_teacher.agent import build_tutor_graph
from open_english_teacher.main import create_app
from open_english_teacher.voice import trim_wav_silence

SPEECH_WAV = Path(__file__).parent / "fixtures" / "speech" / "hello_teacher.wav"
FAKE_REPLY = (
    'Transcript: "Hello teacher. Last summer I visited Edinburgh."\n\n'
    "Lovely! Would you like to try a phrase?"
)


class RecordingFakeChatModel(BaseChatModel):
    """Fake chat model that records received messages for inspection."""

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
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=FAKE_REPLY))])


def _read_samples(wav_bytes: bytes) -> tuple[tuple[int, int, int], list[int]]:
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        params = (wf.getnchannels(), wf.getsampwidth(), wf.getframerate())
        raw = wf.readframes(wf.getnframes())
    return params, list(struct.unpack(f"<{len(raw) // 2}h", raw))


def _loud_span(samples: list[int], threshold: int = 400) -> list[int]:
    loud = [index for index, sample in enumerate(samples) if abs(sample) >= threshold]
    return samples[loud[0] : loud[-1] + 1]


def test_trim_wav_silence_when_given_speech_keeps_every_spoken_sample() -> None:
    # Arrange
    original = SPEECH_WAV.read_bytes()
    original_params, original_samples = _read_samples(original)

    # Act
    trimmed_params, trimmed_samples = _read_samples(trim_wav_silence(original))

    # Assert
    assert original_params == trimmed_params == (1, 2, 16000)
    assert len(trimmed_samples) < len(original_samples)
    assert _loud_span(trimmed_samples) == _loud_span(original_samples)


def test_voice_chat_when_speech_sent_passes_trimmed_audio_to_model_and_disk(
    tmp_path: Path,
) -> None:
    # Arrange
    model = RecordingFakeChatModel(recorded_messages=[])
    app = create_app(tutor_graph=build_tutor_graph(model=model), data_dir=tmp_path)
    client = TestClient(app)
    original = SPEECH_WAV.read_bytes()
    audio_b64 = base64.b64encode(original).decode("ascii")

    # Act
    response = client.post("/api/voice/chat", json={"audio_base64": audio_b64})

    # Assert
    assert response.status_code == 200
    expected = trim_wav_silence(original)
    # LangChain may hand the model its own "audio" block instead of the OpenRouter one.
    block = model.recorded_messages[0][-1].content[1]
    sent_b64 = block["input_audio"]["data"] if "input_audio" in block else block["base64"]
    assert base64.b64decode(sent_b64) == expected
    assert (tmp_path / response.json()["audio_path"]).read_bytes() == expected


def test_voice_chat_when_followed_by_text_turn_gives_model_the_transcript(
    tmp_path: Path,
) -> None:
    # Arrange
    model = RecordingFakeChatModel(recorded_messages=[])
    app = create_app(tutor_graph=build_tutor_graph(model=model), data_dir=tmp_path)
    client = TestClient(app)
    session_id = client.get("/api/sessions/current").json()["session"]["id"]
    audio_b64 = base64.b64encode(SPEECH_WAV.read_bytes()).decode("ascii")
    client.post("/api/voice/chat", json={"audio_base64": audio_b64, "session_id": session_id})
    history = client.get("/api/sessions/current").json()["messages"]

    # Act
    response = client.post(
        "/api/chat",
        json={
            "messages": [*history, {"role": "user", "content": "Which city did I visit?"}],
            "session_id": session_id,
        },
    )

    # Assert
    assert response.status_code == 200
    contents = [message.content for message in model.recorded_messages[-1]]
    assert "\U0001f3a4 Hello teacher. Last summer I visited Edinburgh." in contents
    assert contents[-1] == "Which city did I visit?"
