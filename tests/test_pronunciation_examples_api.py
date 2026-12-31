import base64
import io
import json
import struct
import threading
import wave
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from open_english_teacher.agent import build_tutor_graph
from open_english_teacher.main import create_app
from open_english_teacher.voice.examples import split_examples
from open_english_teacher.voice.tts import SpeechSynthesisError


class FakeExamplesChatModel(BaseChatModel):
    """Fake chat model returning configurable text for examples tests."""

    response_content: Any = "Great effort!"

    @property
    def _llm_type(self) -> str:
        return "fake-examples-chat-model"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        return ChatResult(
            generations=[ChatGeneration(message=AIMessage(content=self.response_content))]
        )


class FakeRouteSynthesizer:
    """Fake TTS synthesizer for FastAPI endpoint tests."""

    def __init__(
        self,
        payload: bytes = b"ID3route-mp3",
        error: Exception | None = None,
    ) -> None:
        self.payload = payload
        self.error = error
        self.calls: list[str] = []
        self._cond = threading.Condition()

    def synthesize(self, text: str) -> bytes:
        with self._cond:
            self.calls.append(text)
            self._cond.notify_all()
        if self.error is not None:
            raise self.error
        return self.payload

    def wait_for_calls(self, count: int, timeout: float = 5.0) -> bool:
        with self._cond:
            return self._cond.wait_for(lambda: len(self.calls) >= count, timeout=timeout)


class _ToolCallingTutorModel(BaseChatModel):
    """Fake chat model that executes scripted AIMessage responses (including tool calls)."""

    responses: list[AIMessage]

    @property
    def _llm_type(self) -> str:
        return "fake-tool-calling-tutor"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "_ToolCallingTutorModel":
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        reply = self.responses.pop(0) if self.responses else AIMessage(content="Great job!")
        return ChatResult(generations=[ChatGeneration(message=reply)])


class _FixedSentenceGenerator:
    def __init__(self, text: str) -> None:
        self._text = text

    def generate(
        self,
        *,
        topic: str,
        difficulty: str,
        recent_sentences: Any,
        level: str = "B2 First",
        focus_words: Any = (),
    ) -> str:
        return self._text


def _make_wav_b64(samples: list[int], sample_rate: int = 16000) -> str:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return base64.b64encode(buf.getvalue()).decode("ascii")


def test_split_examples_when_trailing_json_list_present_strips_line_and_cleans_items() -> None:
    # Arrange
    reply = (
        "Try reading this sentence aloud:\n\n"
        '"Although the weather was miserable, we enjoyed the walk."\n\n'
        '**Examples:** ["  Although the weather was miserable, we enjoyed the walk. ", '
        '"thought", "/θɔːt/", "123", "thought", "enjoyed", "walk", "extra", "ignored"]   \n'
    )

    # Act
    cleaned_reply, examples = split_examples(reply)

    # Assert
    assert "Examples:" not in cleaned_reply
    assert cleaned_reply == (
        "Try reading this sentence aloud:\n\n"
        '"Although the weather was miserable, we enjoyed the walk."'
    )
    assert examples == [
        "Although the weather was miserable, we enjoyed the walk.",
        "thought",
        "enjoyed",
        "walk",
        "extra",
    ]


def test_split_examples_when_malformed_or_absent_returns_clean_reply_and_empty_list() -> None:
    # Arrange
    absent_reply = "Hello! Ready to practise British English?"
    malformed_reply = "Try saying 'thought' with a soft tongue.\n\nExamples: [not valid json"

    # Act
    cleaned_absent, absent_examples = split_examples(absent_reply)
    cleaned_malformed, malformed_examples = split_examples(malformed_reply)

    # Assert
    assert cleaned_absent == absent_reply
    assert absent_examples == []
    assert cleaned_malformed == "Try saying 'thought' with a soft tongue."
    assert malformed_examples == []


def test_split_examples_when_line_wrapped_in_backticks_strips_and_parses_examples() -> None:
    # Arrange
    reply = (
        'Try saying this word clearly:\n\n`Examples: ["thought", "Could you check, please?"]`  \n'
    )

    # Act
    cleaned_reply, examples = split_examples(reply)

    # Assert
    assert cleaned_reply == "Try saying this word clearly:"
    assert examples == ["thought", "Could you check, please?"]


def test_chat_endpoint_when_tutor_includes_examples_strips_line_and_persists_in_session(
    tmp_path: Path,
) -> None:
    # Arrange
    tutor_reply = (
        "Prova a leggere questa frase:\n\n"
        '"Could you check the schedule, please?"\n\n'
        'Examples: ["Could you check the schedule, please?", "schedule"]'
    )
    graph = build_tutor_graph(model=FakeExamplesChatModel(response_content=tutor_reply))
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))
    session_id = client.get("/api/sessions/current").json()["session"]["id"]

    # Act
    response = client.post(
        "/api/chat",
        json={
            "session_id": session_id,
            "messages": [{"role": "user", "content": "Give me a sentence"}],
        },
    )
    resumed = client.get("/api/sessions/current").json()

    # Assert
    assert response.status_code == 200
    payload = response.json()
    assert payload["reply"] == (
        'Prova a leggere questa frase:\n\n"Could you check the schedule, please?"'
    )
    assert payload["examples"] == ["Could you check the schedule, please?", "schedule"]
    assert resumed["messages"] == [
        {"role": "user", "content": "Give me a sentence"},
        {
            "role": "assistant",
            "content": ('Prova a leggere questa frase:\n\n"Could you check the schedule, please?"'),
            "examples": ["Could you check the schedule, please?", "schedule"],
        },
    ]


def test_voice_chat_endpoint_when_tutor_includes_transcript_and_examples_splits_both(
    tmp_path: Path,
) -> None:
    # Arrange
    tutor_reply = (
        'Transcript: "I thought about it."\n\n'
        "Good effort! Focus on the /θ/ sound in **thought**.\n\n"
        'Examples: ["thought", "I thought about it."]'
    )
    graph = build_tutor_graph(model=FakeExamplesChatModel(response_content=tutor_reply))
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))
    session_id = client.get("/api/sessions/current").json()["session"]["id"]
    audio_b64 = _make_wav_b64([2000, -2000, 1800])

    # Act
    response = client.post(
        "/api/voice/chat",
        json={"audio_base64": audio_b64, "session_id": session_id},
    )
    resumed = client.get("/api/sessions/current").json()

    # Assert
    assert response.status_code == 200
    payload = response.json()
    assert payload["transcript"] == "I thought about it."
    assert payload["reply"] == "Good effort! Focus on the /θ/ sound in **thought**."
    assert payload["examples"] == ["thought", "I thought about it."]
    assert resumed["messages"][1] == {
        "role": "assistant",
        "content": "Good effort! Focus on the /θ/ sound in **thought**.",
        "examples": ["thought", "I thought about it."],
    }


def test_pronounce_endpoint_when_uncached_then_cached_synthesizes_once_and_returns_mp3(
    tmp_path: Path,
) -> None:
    # Arrange
    synth = FakeRouteSynthesizer(payload=b"ID3mp3-thought")
    graph = build_tutor_graph(model=FakeExamplesChatModel())
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path, speech_synthesizer=synth))
    session_id = client.get("/api/sessions/current").json()["session"]["id"]

    # Act
    first = client.get(
        "/api/voice/pronounce",
        params={"text": "Thought,", "session_id": session_id},
    )
    second = client.get(
        "/api/voice/pronounce",
        params={"text": "thought", "session_id": session_id},
    )

    # Assert
    assert first.status_code == 200
    assert first.headers["content-type"].startswith("audio/mpeg")
    assert first.content == b"ID3mp3-thought"

    assert second.status_code == 200
    assert second.headers["content-type"].startswith("audio/mpeg")
    assert second.content == b"ID3mp3-thought"
    assert synth.calls == ["thought"]

    actions = [
        json.loads(line)
        for line in (tmp_path / "logs" / "user_actions.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    played = [a for a in actions if a["action"] == "pronunciation_example_played"]
    assert len(played) == 2
    assert played[0]["metadata"] == {"text": "thought", "kind": "word", "cached": False}
    assert played[1]["metadata"] == {"text": "thought", "kind": "word", "cached": True}


def test_pronounce_endpoint_when_text_invalid_returns_bad_request_with_tip(
    tmp_path: Path,
) -> None:
    # Arrange
    graph = build_tutor_graph(model=FakeExamplesChatModel())
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))

    # Act
    response = client.get("/api/voice/pronounce", params={"text": "12345"})

    # Assert
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["message"]
    assert detail["tip"]


def test_pronounce_endpoint_when_synthesizer_fails_returns_service_unavailable_with_tip(
    tmp_path: Path,
) -> None:
    # Arrange
    synth = FakeRouteSynthesizer(error=SpeechSynthesisError("Edge TTS offline"))
    graph = build_tutor_graph(model=FakeExamplesChatModel())
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path, speech_synthesizer=synth))

    # Act
    response = client.get("/api/voice/pronounce", params={"text": "thought"})

    # Assert
    assert response.status_code == 503
    detail = response.json()["detail"]
    assert detail["message"]
    assert detail["tip"]


def test_delete_all_sessions_when_tts_cache_exists_preserves_cached_tts_files(
    tmp_path: Path,
) -> None:
    # Arrange
    synth = FakeRouteSynthesizer(payload=b"ID3persisted")
    graph = build_tutor_graph(model=FakeExamplesChatModel())
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path, speech_synthesizer=synth))
    res = client.get("/api/voice/pronounce", params={"text": "thought"})
    assert res.status_code == 200
    cached_files = list((tmp_path / "tts" / "words").glob("*.mp3"))
    assert len(cached_files) == 1

    # Act
    delete_response = client.delete("/api/sessions")

    # Assert
    assert delete_response.status_code == 200
    assert cached_files[0].is_file()
    assert cached_files[0].read_bytes() == b"ID3persisted"


def test_chat_endpoint_when_tutor_generates_phrase_and_examples_preloads_uncached_items_once_without_play_action(  # noqa: E501
    tmp_path: Path,
) -> None:
    # Arrange
    synth = FakeRouteSynthesizer(payload=b"ID3preloaded")
    tutor_model = _ToolCallingTutorModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "generate_exercise_phrase",
                        "args": {"topic": "travel", "difficulty": "easy"},
                        "id": "call_1",
                    }
                ],
            ),
            AIMessage(
                content=(
                    'Read this aloud:\n\n"We missed the early train."\n\n'
                    'Examples: ["We missed the early train.", "train", "schedule"]'
                )
            ),
        ]
    )
    app = create_app(
        tutor_model=tutor_model,
        sentence_generator=_FixedSentenceGenerator("We missed the early train."),
        data_dir=tmp_path,
        speech_synthesizer=synth,
    )
    client = TestClient(app)
    session_id = client.get("/api/sessions/current").json()["session"]["id"]
    pre_res = client.get(
        "/api/voice/pronounce", params={"text": "schedule", "session_id": session_id}
    )
    assert pre_res.status_code == 200
    assert synth.calls == ["schedule"]

    # Act
    response = client.post(
        "/api/chat",
        json={
            "session_id": session_id,
            "messages": [{"role": "user", "content": "Give me an easy travel sentence"}],
        },
    )

    # Assert
    assert response.status_code == 200
    assert response.json()["examples"] == ["We missed the early train.", "train", "schedule"]
    assert synth.wait_for_calls(3, timeout=5.0)
    assert sorted(synth.calls) == ["schedule", "train", "we missed the early train."]

    actions = [
        json.loads(line)
        for line in (tmp_path / "logs" / "user_actions.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    played = [a for a in actions if a["action"] == "pronunciation_example_played"]
    assert len(played) == 1

    click_res = client.get(
        "/api/voice/pronounce",
        params={"text": "We missed the early train.", "session_id": session_id},
    )
    assert click_res.status_code == 200
    assert click_res.content == b"ID3preloaded"
    assert len(synth.calls) == 3


def test_voice_chat_endpoint_when_tutor_returns_examples_preloads_spoken_examples_in_background(
    tmp_path: Path,
) -> None:
    # Arrange
    synth = FakeRouteSynthesizer(payload=b"ID3voice-preloaded")
    tutor_reply = (
        'Transcript: "I thought about it."\n\n'
        "Focus on thought.\n\n"
        'Examples: ["thought", "I thought about it."]'
    )
    graph = build_tutor_graph(model=FakeExamplesChatModel(response_content=tutor_reply))
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path, speech_synthesizer=synth))
    session_id = client.get("/api/sessions/current").json()["session"]["id"]
    audio_b64 = _make_wav_b64([2000, -2000, 1800])

    # Act
    response = client.post(
        "/api/voice/chat",
        json={"audio_base64": audio_b64, "session_id": session_id},
    )

    # Assert
    assert response.status_code == 200
    assert synth.wait_for_calls(2, timeout=5.0)
    assert sorted(synth.calls) == ["i thought about it.", "thought"]
    assert len(list((tmp_path / "tts" / "words").glob("*.mp3"))) == 1
    assert len(list((tmp_path / "tts" / "phrases").glob("*.mp3"))) == 1


def test_chat_endpoint_when_tts_synthesizer_fails_during_preload_still_returns_tutor_reply(
    tmp_path: Path,
) -> None:
    # Arrange
    synth = FakeRouteSynthesizer(error=SpeechSynthesisError("Edge TTS offline"))
    tutor_reply = 'Try saying this:\n\nExamples: ["Could you check, please?"]'
    graph = build_tutor_graph(model=FakeExamplesChatModel(response_content=tutor_reply))
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path, speech_synthesizer=synth))

    # Act
    response = client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": "Give me a phrase"}]},
    )

    # Assert
    assert response.status_code == 200
    assert response.json()["reply"] == "Try saying this:"
    assert response.json()["examples"] == ["Could you check, please?"]
    assert synth.wait_for_calls(1, timeout=5.0)
