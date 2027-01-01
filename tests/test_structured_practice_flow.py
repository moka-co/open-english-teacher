from __future__ import annotations

import base64
import io
import json
import wave
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from open_english_teacher.main import create_app
from open_english_teacher.practice import SentenceStore
from open_english_teacher.pronunciation import PronunciationReport, WordScore
from open_english_teacher.sessions import SessionStore


def _make_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x20" * 1600)
    return buf.getvalue()


class _ToolCallingFakeModel(BaseChatModel):
    responses: list[AIMessage]
    recorded_prompts: list[str] = []

    @property
    def _llm_type(self) -> str:
        return "fake-tool-calling"

    def bind_tools(self, tools: Any, **kwargs: Any) -> _ToolCallingFakeModel:
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        last_content = messages[-1].content
        if isinstance(last_content, str):
            self.recorded_prompts.append(last_content)
        elif isinstance(last_content, list):
            text_parts = [
                part.get("text", "")
                for part in last_content
                if isinstance(part, dict) and part.get("type") == "text"
            ]
            self.recorded_prompts.append("\n".join(text_parts))
        reply = self.responses.pop(0) if self.responses else AIMessage(content="Great job!")
        return ChatResult(generations=[ChatGeneration(message=reply)])


class _FakeSentenceGenerator:
    def __init__(self, text: str) -> None:
        self._text = text

    def generate(
        self,
        *,
        topic: str,
        difficulty: str,
        recent_sentences: Any,
        level: str = "B2 First",
    ) -> str:
        return self._text


class _SequencePronunciationChecker:
    def __init__(self, reports: list[PronunciationReport]) -> None:
        self._reports = list(reports)
        self.sentences: list[str | None] = []

    def check(
        self, wav_bytes: bytes, *, tutor_message: str | None = None, sentence: str | None = None
    ) -> PronunciationReport:
        self.sentences.append(sentence)
        return self._reports.pop(0)


def _wrong_report(words: list[str], wrong_indices: set[int]) -> PronunciationReport:
    scores = [
        WordScore(
            word=w,
            expected="tɛst",
            heard="tæst" if i in wrong_indices else "tɛst",
            error=1.0 if i in wrong_indices else 0.0,
            wrong=i in wrong_indices,
        )
        for i, w in enumerate(words)
    ]
    return PronunciationReport(
        status="checked",
        sentence=" ".join(words),
        words=scores,
        wrong_count=len(wrong_indices),
    )


def test_chat_when_model_calls_generate_exercise_phrase_saves_sentence_and_replies(
    tmp_path: Path,
) -> None:
    # Arrange
    session_store = SessionStore(data_dir=tmp_path)
    session = session_store.get_or_create_active_session()
    fake_model = _ToolCallingFakeModel(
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
            AIMessage(content="Please read aloud: We missed the early train."),
        ]
    )
    app = create_app(
        data_dir=tmp_path,
        tutor_model=fake_model,
        sentence_generator=_FakeSentenceGenerator("We missed the early train."),
    )
    client = TestClient(app)

    # Act
    response = client.post(
        "/api/chat",
        json={
            "messages": [{"role": "user", "content": "Give me an easy travel sentence"}],
            "session_id": session.id,
        },
    )

    # Assert
    assert response.status_code == 200
    assert "We missed the early train." in response.json()["reply"]
    store = SentenceStore(data_dir=tmp_path)
    active = store.get_active_sentence(session.id)
    assert active is not None
    assert active.topic == "travel and holidays"
    assert active.difficulty == "easy"
    assert active.text == "We missed the early train."


def test_voice_chat_when_three_tries_fail_caps_feedback_at_three_words_and_moves_sentence_to_review(
    tmp_path: Path,
) -> None:
    # Arrange
    session_store = SessionStore(data_dir=tmp_path)
    session = session_store.get_or_create_active_session()
    sentence_store = SentenceStore(data_dir=tmp_path)
    sentence = sentence_store.create_sentence(
        session_id=session.id,
        topic="travel and holidays",
        text="alpha beta gamma delta epsilon",
        difficulty="easy",
    )
    words = ["alpha", "beta", "gamma", "delta", "epsilon"]
    reports = [
        _wrong_report(words, {0, 1, 2, 3}),
        _wrong_report(words, {0, 1, 2, 3}),
        _wrong_report(words, {0, 1, 2, 3}),
    ]
    fake_model = _ToolCallingFakeModel(
        responses=[
            AIMessage(content="Try again."),
            AIMessage(content="One more try."),
            AIMessage(content="Saved for review."),
        ]
    )
    checker = _SequencePronunciationChecker(reports)
    app = create_app(
        data_dir=tmp_path,
        tutor_model=fake_model,
        pronunciation_checker=checker,
    )
    client = TestClient(app)
    audio_b64 = base64.b64encode(_make_wav_bytes()).decode("ascii")

    # Act
    r1 = client.post(
        "/api/voice/chat",
        json={"session_id": session.id, "audio_base64": audio_b64},
    )
    r2 = client.post(
        "/api/voice/chat",
        json={"session_id": session.id, "audio_base64": audio_b64},
    )
    r3 = client.post(
        "/api/voice/chat",
        json={"session_id": session.id, "audio_base64": audio_b64},
    )

    # Assert
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 200

    assert checker.sentences == [sentence.text] * 3
    p1, p2, p3 = fake_model.recorded_prompts
    assert p1.count(": MISPRONOUNCED") <= 3
    for prompt_text in (p1, p2, p3):
        lowered = prompt_text.lower()
        assert "tries remaining" not in lowered
        assert "try remaining" not in lowered
        assert "attempt 1 of 3" not in lowered
        assert "attempt 2 of 3" not in lowered
        assert "attempt 3 of 3" not in lowered
        assert "saved for review" not in lowered
    assert "do not mention attempt numbers" in p1.lower()
    assert "do not mention attempt numbers" in p2.lower()
    assert "wrap up practice" in p3.lower()
    assert "do not ask them to repeat" in p3.lower()
    assert "do not call generate_exercise_phrase" in p3.lower()

    updated = sentence_store.get_sentence(sentence.id)
    assert updated is not None
    assert updated.passed == 0
    assert updated.review_step == 0
    assert updated.next_review_at is not None
    assert updated.next_review_at.endswith("Z")
    assert updated.wrong_words is not None
    assert json.loads(updated.wrong_words) == ["alpha", "beta", "gamma", "delta"]
    assert sentence_store.get_active_sentence(session.id) is None


def test_voice_chat_when_second_try_has_no_errors_marks_sentence_passed(
    tmp_path: Path,
) -> None:
    # Arrange
    session_store = SessionStore(data_dir=tmp_path)
    session = session_store.get_or_create_active_session()
    sentence_store = SentenceStore(data_dir=tmp_path)
    sentence = sentence_store.create_sentence(
        session_id=session.id,
        topic="travel and holidays",
        text="alpha beta gamma",
        difficulty="easy",
    )
    words = ["alpha", "beta", "gamma"]
    reports = [
        _wrong_report(words, {0}),
        _wrong_report(words, set()),
    ]
    fake_model = _ToolCallingFakeModel(
        responses=[
            AIMessage(content="Try alpha again."),
            AIMessage(content="Well done!"),
        ]
    )
    app = create_app(
        data_dir=tmp_path,
        tutor_model=fake_model,
        pronunciation_checker=_SequencePronunciationChecker(reports),
    )
    client = TestClient(app)
    audio_b64 = base64.b64encode(_make_wav_bytes()).decode("ascii")

    # Act
    r1 = client.post(
        "/api/voice/chat",
        json={"session_id": session.id, "audio_base64": audio_b64},
    )
    r2 = client.post(
        "/api/voice/chat",
        json={"session_id": session.id, "audio_base64": audio_b64},
    )

    # Assert
    assert r1.status_code == 200
    assert r2.status_code == 200
    updated = sentence_store.get_sentence(sentence.id)
    assert updated is not None
    assert updated.passed == 1
    assert updated.wrong_words is None
    assert updated.review_step is None
    assert sentence_store.get_active_sentence(session.id) is None


def test_voice_chat_when_try_one_or_two_within_twenty_five_percent_wrong_still_requires_retry(
    tmp_path: Path,
) -> None:
    # Arrange
    session_store = SessionStore(data_dir=tmp_path)
    session = session_store.get_or_create_active_session()
    sentence_store = SentenceStore(data_dir=tmp_path)
    sentence = sentence_store.create_sentence(
        session_id=session.id,
        topic="travel and holidays",
        text="alpha beta gamma delta",
        difficulty="easy",
    )
    words = ["alpha", "beta", "gamma", "delta"]
    reports = [_wrong_report(words, {0}), _wrong_report(words, {1})]
    fake_model = _ToolCallingFakeModel(
        responses=[AIMessage(content="Try alpha again."), AIMessage(content="Try beta again.")]
    )
    app = create_app(
        data_dir=tmp_path,
        tutor_model=fake_model,
        pronunciation_checker=_SequencePronunciationChecker(reports),
    )
    client = TestClient(app)
    audio_b64 = base64.b64encode(_make_wav_bytes()).decode("ascii")

    # Act
    r1 = client.post("/api/voice/chat", json={"session_id": session.id, "audio_base64": audio_b64})
    c1 = client.get("/api/practice/current", params={"session_id": session.id}).json()
    r2 = client.post("/api/voice/chat", json={"session_id": session.id, "audio_base64": audio_b64})
    c2 = client.get("/api/practice/current", params={"session_id": session.id}).json()

    # Assert
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert "practice_passed" not in r1.json()
    assert "practice_passed" not in r2.json()
    assert c1["sentence"]["attempt"] == 2
    assert c2["sentence"]["attempt"] == 3
    updated = sentence_store.get_sentence(sentence.id)
    assert updated is not None
    assert updated.passed == 0
    assert updated.review_step is None


def test_voice_chat_when_try_three_has_exactly_twenty_five_percent_wrong_passes_and_names_words_to_practise(  # noqa: E501
    tmp_path: Path,
) -> None:
    # Arrange
    session_store = SessionStore(data_dir=tmp_path)
    session = session_store.get_or_create_active_session()
    sentence_store = SentenceStore(data_dir=tmp_path)
    words = [f"w{i}" for i in range(1, 9)]
    sentence = sentence_store.create_sentence(
        session_id=session.id,
        topic="travel and holidays",
        text=" ".join(words),
        difficulty="medium",
    )
    reports = [
        _wrong_report(words, {0, 1, 2}),
        _wrong_report(words, {0, 1, 2}),
        _wrong_report(words, {0, 1}),
    ]
    fake_model = _ToolCallingFakeModel(
        responses=[
            AIMessage(content="Try again."),
            AIMessage(content="Try again."),
            AIMessage(content="Well done!"),
        ],
        recorded_prompts=[],
    )
    app = create_app(
        data_dir=tmp_path,
        tutor_model=fake_model,
        pronunciation_checker=_SequencePronunciationChecker(reports),
    )
    client = TestClient(app)
    audio_b64 = base64.b64encode(_make_wav_bytes()).decode("ascii")

    # Act
    r1 = client.post("/api/voice/chat", json={"session_id": session.id, "audio_base64": audio_b64})
    r2 = client.post("/api/voice/chat", json={"session_id": session.id, "audio_base64": audio_b64})
    r3 = client.post("/api/voice/chat", json={"session_id": session.id, "audio_base64": audio_b64})

    # Assert
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 200
    assert r3.json()["practice_passed"] is True
    assert r3.json()["keep_practising"] == ["w1", "w2"]
    updated = sentence_store.get_sentence(sentence.id)
    assert updated is not None
    assert updated.passed == 1
    assert updated.review_step is None
    assert sentence_store.get_active_sentence(session.id) is None

    p3 = fake_model.recorded_prompts[-1]
    assert "w1, w2" in p3
    assert "do not say there were no pronunciation errors" in p3.lower()
    assert "25%" not in p3
    assert "attempt 3 of 3" not in p3.lower()
    assert "try 3" not in p3.lower()


def test_voice_chat_when_best_reading_is_just_above_twenty_five_percent_moves_sentence_to_review(
    tmp_path: Path,
) -> None:
    # Arrange
    session_store = SessionStore(data_dir=tmp_path)
    session = session_store.get_or_create_active_session()
    sentence_store = SentenceStore(data_dir=tmp_path)
    words = [f"w{i}" for i in range(1, 8)]
    sentence = sentence_store.create_sentence(
        session_id=session.id,
        topic="travel and holidays",
        text=" ".join(words),
        difficulty="medium",
    )
    reports = [
        _wrong_report(words, {0, 1, 2}),
        _wrong_report(words, {0, 1}),
        _wrong_report(words, {0, 1, 2, 3}),
    ]
    fake_model = _ToolCallingFakeModel(
        responses=[
            AIMessage(content="Try again."),
            AIMessage(content="Try again."),
            AIMessage(content="Wrap up."),
        ]
    )
    app = create_app(
        data_dir=tmp_path,
        tutor_model=fake_model,
        pronunciation_checker=_SequencePronunciationChecker(reports),
    )
    client = TestClient(app)
    audio_b64 = base64.b64encode(_make_wav_bytes()).decode("ascii")

    # Act
    for _ in range(2):
        client.post("/api/voice/chat", json={"session_id": session.id, "audio_base64": audio_b64})
    r3 = client.post("/api/voice/chat", json={"session_id": session.id, "audio_base64": audio_b64})

    # Assert
    assert r3.status_code == 200
    assert "practice_passed" not in r3.json()
    updated = sentence_store.get_sentence(sentence.id)
    assert updated is not None
    assert updated.passed == 0
    assert updated.review_step == 0


def test_voice_chat_when_earlier_try_is_best_full_reading_passes_on_try_three_with_earlier_words(
    tmp_path: Path,
) -> None:
    # Arrange
    session_store = SessionStore(data_dir=tmp_path)
    session = session_store.get_or_create_active_session()
    sentence_store = SentenceStore(data_dir=tmp_path)
    words = [f"w{i}" for i in range(1, 9)]
    sentence = sentence_store.create_sentence(
        session_id=session.id,
        topic="travel and holidays",
        text=" ".join(words),
        difficulty="medium",
    )
    reports = [
        _wrong_report(words, {0, 1, 2}),
        _wrong_report(words, {1}),
        _wrong_report(words, {2, 3, 4, 5}),
    ]
    fake_model = _ToolCallingFakeModel(
        responses=[
            AIMessage(content="Try again."),
            AIMessage(content="One more try."),
            AIMessage(content="Nice job!"),
        ],
        recorded_prompts=[],
    )
    app = create_app(
        data_dir=tmp_path,
        tutor_model=fake_model,
        pronunciation_checker=_SequencePronunciationChecker(reports),
    )
    client = TestClient(app)
    audio_b64 = base64.b64encode(_make_wav_bytes()).decode("ascii")

    # Act
    client.post("/api/voice/chat", json={"session_id": session.id, "audio_base64": audio_b64})
    client.post("/api/voice/chat", json={"session_id": session.id, "audio_base64": audio_b64})
    after_try_2 = sentence_store.get_sentence(sentence.id)
    r3 = client.post("/api/voice/chat", json={"session_id": session.id, "audio_base64": audio_b64})

    # Assert
    assert after_try_2 is not None and after_try_2.passed == 0
    assert r3.status_code == 200
    assert r3.json()["practice_passed"] is True
    assert r3.json()["keep_practising"] == ["w2"]
    updated = sentence_store.get_sentence(sentence.id)
    assert updated is not None
    assert updated.passed == 1
    assert updated.review_step is None
    assert "w2" in fake_model.recorded_prompts[-1]

    resumed = client.get("/api/sessions/current").json()
    try_3_user_msg = [m for m in resumed["messages"] if m["role"] == "user"][-1]
    assert try_3_user_msg["practice_passed"] is True
    assert try_3_user_msg["keep_practising"] == ["w2"]


def test_voice_chat_when_partial_reading_spoken_gives_feedback_without_using_a_try(
    tmp_path: Path,
) -> None:
    # Arrange
    session_store = SessionStore(data_dir=tmp_path)
    session = session_store.get_or_create_active_session()
    sentence_store = SentenceStore(data_dir=tmp_path)
    words = ["alpha", "beta", "gamma", "delta", "epsilon"]
    sentence = sentence_store.create_sentence(
        session_id=session.id,
        topic="travel and holidays",
        text=" ".join(words),
        difficulty="easy",
    )
    reports = [
        _wrong_report(words, {0, 1}),
        _wrong_report(["alpha", "beta", "gamma"], {0}),
        _wrong_report(["delta", "epsilon"], set()),
    ]
    fake_model = _ToolCallingFakeModel(
        responses=[
            AIMessage(content="Try again."),
            AIMessage(content="Check alpha and read the whole sentence."),
            AIMessage(content="Good start, now read the whole sentence."),
        ],
        recorded_prompts=[],
    )
    app = create_app(
        data_dir=tmp_path,
        tutor_model=fake_model,
        pronunciation_checker=_SequencePronunciationChecker(reports),
    )
    client = TestClient(app)
    audio_b64 = base64.b64encode(_make_wav_bytes()).decode("ascii")

    # Act
    for _ in range(3):
        res = client.post(
            "/api/voice/chat", json={"session_id": session.id, "audio_base64": audio_b64}
        )
        assert res.status_code == 200

    # Assert
    current = client.get("/api/practice/current", params={"session_id": session.id}).json()
    assert current["sentence"]["attempt"] == 2
    updated = sentence_store.get_sentence(sentence.id)
    assert updated is not None
    assert updated.passed == 0
    assert updated.review_step is None
    assert "incomplete reading" in fake_model.recorded_prompts[1].lower()
    assert "incomplete reading" in fake_model.recorded_prompts[2].lower()

    session_events = [
        json.loads(line)
        for line in (tmp_path / "sessions" / f"session_{session.id}.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    wp_events = [e for e in session_events if e.get("event_type") == "word-performance"]
    assert [e.get("attempt") for e in wp_events] == [1, None, None]


def test_voice_chat_when_no_full_reading_at_all_across_three_recordings_stays_on_try_one(
    tmp_path: Path,
) -> None:
    # Arrange
    session_store = SessionStore(data_dir=tmp_path)
    session = session_store.get_or_create_active_session()
    sentence_store = SentenceStore(data_dir=tmp_path)
    sentence = sentence_store.create_sentence(
        session_id=session.id,
        topic="travel and holidays",
        text="alpha beta gamma delta epsilon",
        difficulty="easy",
    )
    reports = [_wrong_report(["alpha", "beta", "gamma"], set()) for _ in range(3)]
    fake_model = _ToolCallingFakeModel(
        responses=[AIMessage(content="Read all of it.") for _ in range(3)]
    )
    app = create_app(
        data_dir=tmp_path,
        tutor_model=fake_model,
        pronunciation_checker=_SequencePronunciationChecker(reports),
    )
    client = TestClient(app)
    audio_b64 = base64.b64encode(_make_wav_bytes()).decode("ascii")

    # Act
    for _ in range(2):
        client.post("/api/voice/chat", json={"session_id": session.id, "audio_base64": audio_b64})
    r3 = client.post("/api/voice/chat", json={"session_id": session.id, "audio_base64": audio_b64})

    # Assert
    assert r3.status_code == 200
    assert "practice_passed" not in r3.json()
    current = client.get("/api/practice/current", params={"session_id": session.id}).json()
    assert current["sentence"]["attempt"] == 1
    updated = sentence_store.get_sentence(sentence.id)
    assert updated is not None
    assert updated.passed == 0
    assert updated.review_step is None
