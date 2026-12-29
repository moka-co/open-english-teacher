from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter

from open_english_teacher.api.errors import http_error
from open_english_teacher.api.routes_voice import decode_recording
from open_english_teacher.api.schemas import (
    ReviewAttemptRequest,
    ReviewAttemptResponse,
    ReviewCardItem,
    ReviewQueueResponse,
)
from open_english_teacher.logging import EventLogger, UserActionEvent, WordPerformanceEvent
from open_english_teacher.practice import (
    MAX_REVIEW_ATTEMPTS_PER_DAY,
    PracticeService,
    SentenceRecord,
    review_step_label,
)
from open_english_teacher.pronunciation import PronunciationChecker, group_wrong_words
from open_english_teacher.pronunciation.models import PronunciationReport
from open_english_teacher.voice.storage import save_audio_recording
from open_english_teacher.words import WordStore


def _to_card_item(
    record: SentenceRecord,
    *,
    attempts_today: int,
) -> ReviewCardItem:
    step = record.review_step if record.review_step is not None else 0
    return ReviewCardItem(
        id=record.id,
        topic=record.topic,
        text=record.text,
        difficulty=record.difficulty,
        wrong_words=record.wrong_word_list,
        review_step=step,
        interval_label=review_step_label(step),
        next_review_at=record.next_review_at or "",
        attempts_today=attempts_today,
        max_attempts_per_day=MAX_REVIEW_ATTEMPTS_PER_DAY,
        remaining_attempts_today=max(0, MAX_REVIEW_ATTEMPTS_PER_DAY - attempts_today),
    )


def create_review_router(
    *,
    data_dir: Path,
    event_logger: EventLogger,
    practice_service: PracticeService,
    word_store: WordStore,
    pronunciation_checker: PronunciationChecker | None = None,
) -> APIRouter:
    """Create the spaced review queue and read-aloud attempt router."""
    router = APIRouter()
    sentence_store = practice_service.sentence_store

    @router.get("/api/review/due", response_model=ReviewQueueResponse)
    def get_due_reviews() -> ReviewQueueResponse:
        now = datetime.now(UTC)
        due_records = sentence_store.list_due_reviews(now=now)
        due_cards = [
            _to_card_item(
                record,
                attempts_today=sentence_store.count_review_attempts_today(record.id, now=now),
            )
            for record in due_records
        ]
        upcoming_count, next_due_at = sentence_store.get_upcoming_review_summary(now=now)
        return ReviewQueueResponse(
            due_cards=due_cards,
            upcoming_count=upcoming_count,
            next_due_at=next_due_at,
        )

    @router.post("/api/review/{sentence_id}/attempt", response_model=ReviewAttemptResponse)
    def submit_review_attempt(
        sentence_id: int,
        request: ReviewAttemptRequest,
    ) -> ReviewAttemptResponse:
        now = datetime.now(UTC)
        now_iso = now.replace(microsecond=0).isoformat().replace("+00:00", "Z")
        with sentence_store._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sentences WHERE id = ?",
                (sentence_id,),
            ).fetchone()
        if row is None:
            raise http_error(404, "Review flashcard not found.", "Refresh the review queue.")
        record = sentence_store._row_to_record(row)
        if record.review_step is None or record.next_review_at is None:
            raise http_error(404, "This sentence is not in review.", "Refresh the review queue.")

        if record.next_review_at > now_iso:
            raise http_error(
                400,
                "This flashcard is not due yet.",
                "Wait until its scheduled review time.",
            )

        attempts_today = sentence_store.count_review_attempts_today(sentence_id, now=now)
        if attempts_today >= MAX_REVIEW_ATTEMPTS_PER_DAY:
            raise http_error(
                400,
                "Daily review attempt limit reached for this flashcard.",
                "Try again tomorrow.",
            )

        trimmed_wav = decode_recording(request.audio_base64)
        audio_path = save_audio_recording(trimmed_wav, data_dir=data_dir)
        event_logger.log_user_action(
            UserActionEvent(
                action="review_attempt_submitted",
                session_id=request.session_id,
                metadata={"sentence_id": record.id, "audio_path": audio_path},
            )
        )

        report = PronunciationReport(status="unavailable")
        if pronunciation_checker is not None:
            report = pronunciation_checker.check(
                trimmed_wav, tutor_message=record.text, sentence=record.text
            )

        if report.status != "checked":
            remaining = max(0, MAX_REVIEW_ATTEMPTS_PER_DAY - attempts_today)
            return ReviewAttemptResponse(
                card_id=record.id,
                passed=False,
                outcome="unscored",
                feedback="Could not score pronunciation clearly. Please try recording again.",
                audio_path=audio_path,
                pronunciation_status=report.status,
                words=report.words,
                examples=[record.text],
                attempt_today=attempts_today,
                remaining_attempts_today=remaining,
                updated_card=_to_card_item(record, attempts_today=attempts_today),
            )

        word_store.record_scores(report.words, session_id=request.session_id)
        outcome = practice_service.evaluate_review_attempt(
            sentence=record,
            report=report,
            now=now,
        )
        event_logger.log_word_performance(
            WordPerformanceEvent(
                session_id=request.session_id,
                sentence=report.sentence,
                word_scores={
                    f"{position}:{score.word}": score.error
                    for position, score in enumerate(report.words, start=1)
                    if score.error is not None
                },
                audio_path=audio_path,
                sentence_id=record.id,
                topic=record.topic,
                attempt=outcome.attempt_today,
                source="review",
                timestamp=now_iso,
            )
        )

        blocks = group_wrong_words(report.words)
        wrong_in_block = (
            list(dict.fromkeys(w.example or w.word for w in blocks[0].wrong_words))[:4]
            if blocks
            else []
        )
        examples = [record.text, *wrong_in_block]

        updated_card = (
            _to_card_item(outcome.sentence, attempts_today=outcome.attempt_today)
            if outcome.outcome == "retry"
            else None
        )
        return ReviewAttemptResponse(
            card_id=record.id,
            passed=outcome.passed,
            outcome=outcome.outcome,
            feedback=outcome.feedback,
            audio_path=audio_path,
            pronunciation_status=report.status,
            words=report.words,
            examples=examples,
            attempt_today=outcome.attempt_today,
            remaining_attempts_today=outcome.remaining_attempts_today,
            updated_card=updated_card,
        )

    return router
