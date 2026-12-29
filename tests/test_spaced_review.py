from __future__ import annotations

import base64
import io
import random
import wave
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from open_english_teacher.config import Settings
from open_english_teacher.db import init_db
from open_english_teacher.logging import EventLogger, WordPerformanceEvent
from open_english_teacher.main import create_app
from open_english_teacher.practice import (
    PracticeService,
    SentenceStore,
    should_pick_due_review,
)
from open_english_teacher.pronunciation.models import PronunciationReport, WordScore
from open_english_teacher.sessions import SessionStore
from open_english_teacher.words import WordStore


def make_wav_bytes(duration_s: float = 0.25, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x10" * int(duration_s * sample_rate))
    return buf.getvalue()


def _make_report(
    sentence: str,
    *,
    wrong_words: set[str] | None = None,
    status: str = "checked",
) -> PronunciationReport:
    wrong_set = {w.lower() for w in (wrong_words or set())}
    words: list[WordScore] = []
    for raw in sentence.split():
        clean = raw.strip(".,!?;:\"'").lower()
        is_wrong = clean in wrong_set
        words.append(
            WordScore(
                word=clean,
                error=0.65 if is_wrong else 0.05,
                expected="tɛst",
                heard="bæd" if is_wrong else "tɛst",
                wrong=is_wrong,
            )
        )
    return PronunciationReport(
        status=status,
        sentence=sentence,
        words=words,
    )


def _setup_stores(tmp_path: Path) -> tuple[Path, SentenceStore, SessionStore, EventLogger, int]:
    data_dir = tmp_path / "data"
    db_path = data_dir / "app.db"
    init_db(db_path)
    session_store = SessionStore(data_dir)
    session = session_store.get_or_create_active_session()
    sentence_store = SentenceStore(data_dir)
    event_logger = EventLogger(data_dir)
    return data_dir, sentence_store, session_store, event_logger, session.id


class _DummyGenerator:
    def generate(
        self, *, topic: str, difficulty: str, recent_sentences: list[str], level: str
    ) -> str:
        return "The ship sailed across the quiet bay."


def test_review_schedule_when_card_passed_across_all_five_steps_advances_and_graduates(
    tmp_path: Path,
) -> None:
    # Arrange
    _, sentence_store, session_store, event_logger, session_id = _setup_stores(tmp_path)
    service = PracticeService(
        sentence_store=sentence_store,
        session_store=session_store,
        generator=_DummyGenerator(),
    )
    t0 = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)
    created = sentence_store.create_sentence(
        session_id=session_id,
        topic="travel and holidays",
        text="The ship sailed across the quiet bay.",
        difficulty="easy",
    )
    card = sentence_store.move_to_review(created.id, wrong_words=["ship"], now=t0)
    assert card.review_step == 0
    assert card.next_review_at == "2026-12-23T09:00:00Z"

    expected_steps = [
        (timedelta(hours=24), "advanced", 1, timedelta(hours=48)),
        (timedelta(hours=48), "advanced", 2, timedelta(hours=72)),
        (timedelta(hours=72), "advanced", 3, timedelta(hours=168)),
        (timedelta(hours=168), "advanced", 4, timedelta(hours=336)),
        (timedelta(hours=336), "completed", None, None),
    ]

    # Act & Assert
    current_time = t0
    current_card = card
    for wait_delta, expected_outcome, expected_step, next_delta in expected_steps:
        current_time = current_time + wait_delta
        report = _make_report(current_card.text)
        outcome = service.evaluate_review_attempt(
            sentence=current_card,
            report=report,
            now=current_time,
        )
        event_logger.log_word_performance(
            WordPerformanceEvent(
                session_id=session_id,
                sentence=current_card.text,
                word_scores={w.word: w.error for w in report.words if w.error is not None},
                sentence_id=current_card.id,
                topic=current_card.topic,
                attempt=outcome.attempt_today,
                source="review",
                timestamp=current_time.isoformat().replace("+00:00", "Z"),
            )
        )
        assert outcome.outcome == expected_outcome
        assert outcome.passed is True
        assert outcome.sentence.passed == 1
        assert outcome.sentence.review_step == expected_step
        if next_delta is None:
            assert outcome.sentence.next_review_at is None
        else:
            expected_next = (current_time + next_delta).isoformat().replace("+00:00", "Z")
            assert outcome.sentence.next_review_at == expected_next
        current_card = outcome.sentence

    assert sentence_store.get_learned_counts()["travel and holidays"]["easy"] == 1


def test_review_schedule_when_three_daily_attempts_fail_steps_back_or_stays_at_24h(
    tmp_path: Path,
) -> None:
    # Arrange
    _, sentence_store, session_store, event_logger, session_id = _setup_stores(tmp_path)
    service = PracticeService(
        sentence_store=sentence_store,
        session_store=session_store,
        generator=_DummyGenerator(),
    )
    t0 = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)

    c1_raw = sentence_store.create_sentence(
        session_id=session_id,
        topic="travel and holidays",
        text="The ship sailed across the bay.",
        difficulty="easy",
    )
    card1 = sentence_store.move_to_review(c1_raw.id, wrong_words=["ship"], now=t0)

    c2_raw = sentence_store.create_sentence(
        session_id=session_id,
        topic="travel and holidays",
        text="The train arrived on time.",
        difficulty="medium",
    )
    sentence_store.move_to_review(c2_raw.id, wrong_words=["train"], now=t0)
    card2 = sentence_store.advance_review(c2_raw.id, next_step=2, now=t0)
    assert card2.review_step == 2

    attempt_time = datetime(2026, 12, 23, 10, 0, tzinfo=UTC)

    # Act — Card 1 (step 0) fails 3 times on same day
    for expected_remaining, expected_outcome in [
        (2, "retry"),
        (1, "retry"),
        (0, "stepped_back"),
    ]:
        report1 = _make_report(card1.text, wrong_words={"ship"})
        out1 = service.evaluate_review_attempt(
            sentence=card1,
            report=report1,
            now=attempt_time,
        )
        event_logger.log_word_performance(
            WordPerformanceEvent(
                session_id=session_id,
                sentence=card1.text,
                word_scores={w.word: w.error for w in report1.words if w.error is not None},
                sentence_id=card1.id,
                topic=card1.topic,
                attempt=out1.attempt_today,
                source="review",
                timestamp=attempt_time.isoformat().replace("+00:00", "Z"),
            )
        )
        # Assert
        assert out1.outcome == expected_outcome
        assert out1.remaining_attempts_today == expected_remaining
        card1 = out1.sentence

    assert card1.review_step == 0
    assert card1.next_review_at == (attempt_time + timedelta(hours=24)).isoformat().replace(
        "+00:00", "Z"
    )

    # Act — Card 2 (step 2) fails 3 times on same day
    for _ in range(3):
        report2 = _make_report(card2.text, wrong_words={"train"})
        out2 = service.evaluate_review_attempt(
            sentence=card2,
            report=report2,
            now=attempt_time,
        )
        event_logger.log_word_performance(
            WordPerformanceEvent(
                session_id=session_id,
                sentence=card2.text,
                word_scores={w.word: w.error for w in report2.words if w.error is not None},
                sentence_id=card2.id,
                topic=card2.topic,
                attempt=out2.attempt_today,
                source="review",
                timestamp=attempt_time.isoformat().replace("+00:00", "Z"),
            )
        )
        card2 = out2.sentence

    # Assert
    assert out2.outcome == "stepped_back"
    assert card2.review_step == 1
    assert card2.next_review_at == (attempt_time + timedelta(hours=48)).isoformat().replace(
        "+00:00", "Z"
    )


def test_should_pick_due_review_when_due_and_new_exist_follows_seventy_thirty_mix() -> None:
    # Arrange
    rng = random.Random(42)

    # Act & Assert
    assert should_pick_due_review(has_due_reviews=False, has_new_remaining=True) is False
    assert should_pick_due_review(has_due_reviews=True, has_new_remaining=False) is True

    picks = sum(
        1
        for _ in range(1000)
        if should_pick_due_review(has_due_reviews=True, has_new_remaining=True, rng=rng)
    )
    assert 250 <= picks <= 350


class _FakePronunciationChecker:
    def __init__(self, wrong_words: set[str] | None = None) -> None:
        self.wrong_words = wrong_words or set()

    def check(
        self, audio_bytes: bytes, *, tutor_message: str | None = None, sentence: str | None = None
    ) -> PronunciationReport:
        return _make_report(tutor_message or "Ship is big", wrong_words=self.wrong_words)


def test_review_endpoints_when_due_card_read_aloud_scores_audio_updates_schedule_and_word_progress(
    tmp_path: Path,
) -> None:
    # Arrange
    data_dir = tmp_path / "data"
    db_path = data_dir / "app.db"
    init_db(db_path)
    session = SessionStore(data_dir).get_or_create_active_session()
    sentence_store = SentenceStore(data_dir)
    word_store = WordStore(data_dir)

    past = datetime.now(UTC) - timedelta(hours=2)
    future = datetime.now(UTC) + timedelta(hours=24)

    due_raw = sentence_store.create_sentence(
        session_id=session.id,
        topic="travel and holidays",
        text="Ship is big",
        difficulty="easy",
    )
    due_card = sentence_store.move_to_review(
        due_raw.id, wrong_words=["ship"], now=past - timedelta(hours=24)
    )

    future_raw = sentence_store.create_sentence(
        session_id=session.id,
        topic="travel and holidays",
        text="Train is fast",
        difficulty="easy",
    )
    sentence_store.move_to_review(future_raw.id, wrong_words=["train"], now=future)

    checker = _FakePronunciationChecker(wrong_words={"ship"})

    settings = Settings(
        data_dir=data_dir,
        openrouter_api_key="test-key",
    )
    app = create_app(settings=settings, data_dir=data_dir, pronunciation_checker=checker)
    client = TestClient(app)

    wav_b64 = base64.b64encode(make_wav_bytes()).decode("ascii")

    # Act 1: GET /api/review/due
    due_resp = client.get("/api/review/due")

    # Assert 1
    assert due_resp.status_code == 200
    due_data = due_resp.json()
    assert len(due_data["due_cards"]) == 1, due_data
    assert due_data["due_cards"][0]["id"] == due_card.id
    assert due_data["due_cards"][0]["interval_label"] == "24 hours"
    assert due_data["due_cards"][0]["wrong_words"] == ["ship"]
    assert due_data["due_cards"][0]["remaining_attempts_today"] == 3
    assert due_data["upcoming_count"] == 1

    # Act 2: POST /api/review/{due_id}/attempt with mispronounced "ship"
    retry_resp = client.post(
        f"/api/review/{due_card.id}/attempt",
        json={"audio_base64": wav_b64, "session_id": session.id},
    )

    # Assert 2
    assert retry_resp.status_code == 200
    retry_data = retry_resp.json()
    assert retry_data["outcome"] == "retry"
    assert retry_data["passed"] is False
    assert retry_data["remaining_attempts_today"] == 2
    assert retry_data["updated_card"]["wrong_words"] == ["ship"]
    assert retry_data["examples"] == ["Ship is big", "ship"]

    # Act 3: Switch fake checker to clean pronunciation and retry
    checker.wrong_words = set()
    pass_resp = client.post(
        f"/api/review/{due_card.id}/attempt",
        json={"audio_base64": wav_b64, "session_id": session.id},
    )

    # Assert 3
    assert pass_resp.status_code == 200
    pass_data = pass_resp.json()
    assert pass_data["outcome"] == "advanced", pass_data
    assert pass_data["passed"] is True
    assert pass_data["updated_card"] is None

    word_rows = {w.word: w.status for w in word_store.list_words()}
    assert word_rows.get("ship") == "corrected"

    after_resp = client.get("/api/review/due")
    assert after_resp.status_code == 200
    after_data = after_resp.json()
    assert after_data["due_cards"] == []
    assert after_data["upcoming_count"] == 2

    session_log_path = data_dir / "sessions" / f"session_{session.id}.jsonl"
    session_log = session_log_path.read_text(encoding="utf-8")
    assert '"review_attempt_submitted"' in session_log
