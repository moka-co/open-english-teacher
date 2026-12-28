"""Tests for the GET /api/statistics endpoint."""

from pathlib import Path

from fastapi.testclient import TestClient

from open_english_teacher.config import DifficultySplit, Settings
from open_english_teacher.logging import EventLogger
from open_english_teacher.logging.events import UserActionEvent
from open_english_teacher.main import create_app
from open_english_teacher.practice import SentenceStore
from open_english_teacher.pronunciation.models import WordScore
from open_english_teacher.sessions import SessionStore
from open_english_teacher.words import WordStore


def test_statistics_endpoint_when_fresh_database_returns_zero_totals_and_fourteen_missing_topics(
    tmp_path: Path,
) -> None:
    # Arrange
    app = create_app(data_dir=tmp_path)
    client = TestClient(app)

    # Act
    response = client.get("/api/statistics")

    # Assert
    assert response.status_code == 200
    payload = response.json()
    assert payload["last_session"] is None
    assert payload["totals"]["new_words_learned"] == 0
    assert payload["totals"]["words_corrected"] == 0
    assert payload["totals"]["minutes_active"] == 0.0
    assert payload["totals"]["completed_topics"] == 0
    assert payload["totals"]["total_topics"] == 14
    assert payload["totals"]["missing_topics"] == 14
    assert len(payload["topics"]) == 14
    assert len(payload["missing_topics"]) == 14
    first_topic = payload["topics"][0]
    assert first_topic["target_sentences"] == 60
    assert first_topic["easy_target"] == 10
    assert first_topic["medium_target"] == 30
    assert first_topic["hard_target"] == 20
    assert first_topic["completed"] is False


def test_statistics_endpoint_when_previous_session_closed_returns_last_session_summary_and_active_minutes(  # noqa: E501
    tmp_path: Path,
) -> None:
    # Arrange
    app = create_app(data_dir=tmp_path)
    client = TestClient(app)
    session_store = SessionStore(data_dir=tmp_path)
    event_logger = EventLogger(data_dir=tmp_path)
    word_store = WordStore(data_dir=tmp_path)

    session1 = session_store.get_or_create_active_session()
    event_logger.log_user_action(
        UserActionEvent(
            session_id=session1.id,
            action="send_message",
            timestamp="2026-01-01T10:00:00Z",
        )
    )
    event_logger.log_user_action(
        UserActionEvent(
            session_id=session1.id,
            action="send_message",
            timestamp="2026-01-01T10:02:00Z",
        )
    )
    event_logger.log_user_action(
        UserActionEvent(
            session_id=session1.id,
            action="send_message",
            timestamp="2026-01-01T10:10:00Z",
        )
    )

    word_store.record_scores(
        [
            WordScore(word="apple", expected="æ p ə l", heard="æ p ə l", error=0.0, wrong=False),
            WordScore(
                word="banana",
                expected="b ə n ɑː n ə",
                heard="b ə n ɑː n ə",
                error=0.0,
                wrong=False,
            ),
            WordScore(word="thorough", expected="θ ʌ ɹ ə", heard="t ʌ ɹ ə", error=0.25, wrong=True),
        ],
        session_id=session1.id,
    )
    word_store.record_scores(
        [
            WordScore(word="thorough", expected="θ ʌ ɹ ə", heard="θ ʌ ɹ ə", error=0.0, wrong=False),
        ],
        session_id=session1.id,
    )

    session2 = session_store.clear_active_session()

    # Act
    response = client.get("/api/statistics")

    # Assert
    assert response.status_code == 200
    payload = response.json()
    last_session = payload["last_session"]
    assert last_session is not None
    assert last_session["session_id"] == session1.id
    assert last_session["is_active"] is False
    assert last_session["new_words_learned"] == 2
    assert last_session["words_corrected"] == 1
    assert last_session["minutes_active"] == 2.0
    assert payload["current_session"]["session_id"] == session2.id
    difficult = {item["word"]: item for item in payload["difficult_words"]}
    assert "thorough" in difficult
    assert difficult["thorough"]["times_wrong"] == 1


def test_statistics_endpoint_when_topic_reaches_target_marks_topic_completed_and_excludes_from_missing(  # noqa: E501
    tmp_path: Path,
) -> None:
    # Arrange
    custom_settings = Settings(difficulty_split=DifficultySplit(easy=1, medium=1, hard=1))
    app = create_app(data_dir=tmp_path, settings=custom_settings)
    client = TestClient(app)
    sentence_store = SentenceStore(data_dir=tmp_path)

    session = SessionStore(data_dir=tmp_path).get_or_create_active_session()

    for difficulty, text in [
        ("easy", "I like playing sport."),
        ("medium", "She enjoys competitive sport every weekend."),
        ("hard", "International sport fosters diplomacy across nations."),
    ]:
        sentence = sentence_store.create_sentence(
            session_id=session.id,
            topic="sport",
            difficulty=difficulty,  # type: ignore[arg-type]
            text=text,
        )
        sentence_store.mark_passed(sentence.id)

    science_sentence = sentence_store.create_sentence(
        session_id=session.id,
        topic="science",
        difficulty="easy",
        text="Science helps us understand nature.",
    )
    sentence_store.mark_passed(science_sentence.id)

    # Act
    response = client.get("/api/statistics")

    # Assert
    assert response.status_code == 200
    payload = response.json()
    topics_by_name = {item["topic"]: item for item in payload["topics"]}
    assert topics_by_name["sport"]["learned_sentences"] == 3
    assert topics_by_name["sport"]["target_sentences"] == 3
    assert topics_by_name["sport"]["remaining_sentences"] == 0
    assert topics_by_name["sport"]["completed"] is True
    assert topics_by_name["science"]["learned_sentences"] == 1
    assert topics_by_name["science"]["remaining_sentences"] == 2
    assert topics_by_name["science"]["completed"] is False
    assert payload["totals"]["completed_topics"] == 1
    assert payload["totals"]["missing_topics"] == 13
    assert "sport" not in payload["missing_topics"]
    assert "science" in payload["missing_topics"]
