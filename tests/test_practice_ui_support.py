"""Tests for the data the practice card, history, and statistics screens need."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from open_english_teacher.agent import bind_session_id, create_generate_exercise_phrase_tool
from open_english_teacher.logging import EventLogger, WordPerformanceEvent
from open_english_teacher.main import create_app
from open_english_teacher.practice import LLMSentenceGenerator, PracticeService, SentenceStore
from open_english_teacher.pronunciation import WordScore
from open_english_teacher.sessions import SessionStore
from open_english_teacher.words import WordStore

SENTENCE = "The weather was rather cold."


class _RecordingGenerator:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def generate(self, **kwargs: Any) -> str:
        self.calls.append(kwargs)
        return SENTENCE


class _AlwaysReview(random.Random):
    """Random source that always chooses a due review when reviews are allowed."""

    def random(self) -> float:
        return 0.0


class _PromptCapturingModel(FakeListChatModel):
    prompts: list[str] = []

    def _generate(self, messages: Any, *args: Any, **kwargs: Any) -> ChatResult:
        self.prompts.append(str(messages[-1].content))
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=SENTENCE))])


def _app(tmp_path: Path) -> FastAPI:
    """Build the app with fakes only, so no test can reach a real model."""
    return create_app(
        data_dir=tmp_path,
        tutor_model=FakeListChatModel(responses=["Hello!"]),
        sentence_generator=_RecordingGenerator(),
    )


def _service(tmp_path: Path, generator: Any) -> PracticeService:
    return PracticeService(
        sentence_store=SentenceStore(data_dir=tmp_path),
        session_store=SessionStore(data_dir=tmp_path),
        generator=generator,
    )


def _log_attempt(tmp_path: Path, session_id: int, sentence_id: int) -> None:
    EventLogger(data_dir=tmp_path).log_word_performance(
        WordPerformanceEvent(
            session_id=session_id,
            sentence=SENTENCE,
            word_scores={},
            sentence_id=sentence_id,
            attempt=1,
            source="practice",
        )
    )


def test_current_practice_when_no_sentence_is_active_returns_null(tmp_path: Path) -> None:
    # Arrange
    client = TestClient(_app(tmp_path))
    session = SessionStore(data_dir=tmp_path).get_or_create_active_session()

    # Act
    response = client.get("/api/practice/current", params={"session_id": session.id})

    # Assert
    assert response.status_code == 200
    assert response.json() == {"sentence": None}


def test_current_practice_when_one_try_was_made_returns_sentence_and_second_try(
    tmp_path: Path,
) -> None:
    # Arrange
    client = TestClient(_app(tmp_path))
    session = SessionStore(data_dir=tmp_path).get_or_create_active_session()
    sentence = SentenceStore(data_dir=tmp_path).create_sentence(
        session_id=session.id, topic="sport", text=SENTENCE, difficulty="easy"
    )
    _log_attempt(tmp_path, session.id, sentence.id)

    # Act
    payload = client.get("/api/practice/current", params={"session_id": session.id}).json()

    # Assert
    assert payload["sentence"] == {
        "id": sentence.id,
        "topic": "sport",
        "text": SENTENCE,
        "difficulty": "easy",
        "is_review": False,
        "attempt": 2,
        "max_attempts": 3,
    }


@pytest.mark.parametrize("finish", ["passed", "review"])
def test_current_practice_when_sentence_is_finished_returns_null(
    tmp_path: Path, finish: str
) -> None:
    # Arrange
    client = TestClient(_app(tmp_path))
    session = SessionStore(data_dir=tmp_path).get_or_create_active_session()
    store = SentenceStore(data_dir=tmp_path)
    sentence = store.create_sentence(
        session_id=session.id, topic="sport", text=SENTENCE, difficulty="easy"
    )
    if finish == "passed":
        store.mark_passed(sentence.id)
    else:
        store.move_to_review(sentence.id, ["weather"])

    # Act
    payload = client.get("/api/practice/current", params={"session_id": session.id}).json()

    # Assert
    assert payload == {"sentence": None}


def test_session_summary_when_chat_has_sentences_includes_first_topic(tmp_path: Path) -> None:
    # Arrange
    client = TestClient(_app(tmp_path))
    session = SessionStore(data_dir=tmp_path).get_or_create_active_session()
    store = SentenceStore(data_dir=tmp_path)
    for topic in ("sport", "science"):
        store.create_sentence(session_id=session.id, topic=topic, text=topic, difficulty="easy")

    # Act
    payload = client.get("/api/sessions/current").json()

    # Assert
    assert payload["session"]["topic"] == "sport"
    assert payload["sessions"][0]["topic"] == "sport"


def test_session_summary_when_chat_has_no_sentences_has_no_topic(tmp_path: Path) -> None:
    # Arrange
    client = TestClient(_app(tmp_path))

    # Act
    payload = client.get("/api/sessions/current").json()

    # Assert
    assert payload["session"]["topic"] is None
    assert payload["sessions"] == []


def test_statistics_when_sentences_learned_counts_only_those_from_last_seven_days(
    tmp_path: Path,
) -> None:
    # Arrange
    client = TestClient(_app(tmp_path))
    session = SessionStore(data_dir=tmp_path).get_or_create_active_session()
    store = SentenceStore(data_dir=tmp_path)
    now = datetime.now(UTC).replace(microsecond=0)
    for days_ago, passed in ((1, True), (2, False), (10, True)):
        created = (now - timedelta(days=days_ago)).isoformat().replace("+00:00", "Z")
        sentence = store.create_sentence(
            session_id=session.id,
            topic="sport",
            text=f"Sentence {days_ago}.",
            difficulty="easy",
            created_at=created,
        )
        if passed:
            store.mark_passed(sentence.id)

    # Act
    totals = client.get("/api/statistics").json()["totals"]

    # Assert
    assert totals["new_sentences_this_week"] == 1


def test_exercise_tool_when_focus_words_bound_passes_them_and_skips_due_reviews(
    tmp_path: Path,
) -> None:
    # Arrange
    generator = _RecordingGenerator()
    service = _service(tmp_path, generator)
    session = service.session_store.get_or_create_active_session()
    old = service.sentence_store.create_sentence(
        session_id=session.id, topic="sport", text="Old card.", difficulty="easy"
    )
    service.sentence_store.move_to_review(
        old.id, ["old"], now=datetime.now(UTC) - timedelta(days=3)
    )
    service.rng = _AlwaysReview()
    tool = create_generate_exercise_phrase_tool(service)

    # Act
    with bind_session_id(session.id, focus_words=["weather", "rather"]):
        result = tool.invoke({})

    # Assert
    assert "Review: true" not in result
    assert generator.calls[0]["focus_words"] == ("weather", "rather")


def test_sentence_generator_when_focus_words_given_asks_for_them_in_prompt() -> None:
    # Arrange
    model = _PromptCapturingModel(responses=[SENTENCE], prompts=[])

    # Act
    LLMSentenceGenerator(model=model).generate(
        topic="sport", difficulty="easy", recent_sentences=[], focus_words=["weather", "rather"]
    )

    # Assert
    assert "weather, rather" in model.prompts[0]


def test_chat_when_too_many_focus_words_sent_returns_validation_error(tmp_path: Path) -> None:
    # Arrange
    client = TestClient(_app(tmp_path))

    # Act
    response = client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": "Hi"}], "focus_words": ["a"] * 9},
    )

    # Assert
    assert response.status_code == 422


def test_statistics_when_newest_closed_chat_was_empty_shows_last_real_session(
    tmp_path: Path,
) -> None:
    # Arrange
    client = TestClient(_app(tmp_path))
    store = SessionStore(data_dir=tmp_path)
    real = store.get_or_create_active_session()
    WordStore(data_dir=tmp_path).record_scores(
        [WordScore(word="weather", error=0.0, wrong=False, expected="w", heard="w")],
        session_id=real.id,
    )
    store.clear_active_session()
    store.clear_active_session()

    # Act
    payload = client.get("/api/statistics").json()

    # Assert
    assert payload["last_session"]["session_id"] == real.id


def _say_hello(client: TestClient) -> int:
    session_id = client.get("/api/sessions/current").json()["session"]["id"]
    client.post(
        "/api/chat",
        json={"session_id": session_id, "messages": [{"role": "user", "content": "Hi"}]},
    )
    return int(session_id)


def test_current_session_when_page_reloaded_keeps_the_same_chat(tmp_path: Path) -> None:
    # Arrange
    client = TestClient(_app(tmp_path))
    chat_id = _say_hello(client)

    # Act
    client.post("/api/sessions/end")
    reloaded = client.get("/api/sessions/current").json()

    # Assert
    assert reloaded["session"]["id"] == chat_id
    assert reloaded["session"]["ended_at"] is None
    assert len(reloaded["messages"]) == 2


def test_current_session_when_reloaded_after_new_session_stays_on_empty_chat(
    tmp_path: Path,
) -> None:
    # Arrange
    client = TestClient(_app(tmp_path))
    chat_id = _say_hello(client)
    client.post("/api/sessions/clear")

    # Act
    client.post("/api/sessions/end")
    reloaded = client.get("/api/sessions/current").json()

    # Assert
    assert reloaded["session"]["id"] != chat_id
    assert reloaded["messages"] == []


def test_current_session_when_open_chat_deleted_does_not_reopen_an_older_one(
    tmp_path: Path,
) -> None:
    # Arrange
    client = TestClient(_app(tmp_path))
    _say_hello(client)
    client.post("/api/sessions/clear")
    newer_id = _say_hello(client)

    # Act
    client.delete(f"/api/sessions/{newer_id}")
    client.post("/api/sessions/end")
    reloaded = client.get("/api/sessions/current").json()

    # Assert
    assert reloaded["messages"] == []


def test_current_session_when_data_is_not_kept_starts_empty_after_reload(
    tmp_path: Path,
) -> None:
    # Arrange
    client = TestClient(_app(tmp_path))
    chat_id = _say_hello(client)
    client.patch("/api/user/settings", json={"keep_data": False})

    # Act
    client.post("/api/sessions/end")
    reloaded = client.get("/api/sessions/current").json()

    # Assert
    assert reloaded["session"]["id"] != chat_id
    assert reloaded["messages"] == []
