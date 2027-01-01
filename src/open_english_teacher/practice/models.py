from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, Field

from open_english_teacher.config import Difficulty

MAX_SENTENCE_TRIES = 3
MAX_TRY_3_WRONG_RATIO = 0.25
FIRST_REVIEW_HOURS = 24
RECENT_SENTENCES_LIMIT = 20
REVIEW_INTERVAL_HOURS: tuple[int, ...] = (24, 48, 72, 168, 336)
REVIEW_STEP_LABELS: tuple[str, ...] = ("24 hours", "48 hours", "72 hours", "1 week", "2 weeks")
MAX_REVIEW_ATTEMPTS_PER_DAY = 3
REVIEW_SESSION_MIX_RATIO = 0.30


def review_step_label(step: int) -> str:
    """Return a human-readable label for a spaced review step."""
    return REVIEW_STEP_LABELS[min(max(step, 0), len(REVIEW_STEP_LABELS) - 1)]


class SentenceRecord(BaseModel):
    """Row from the SQLite `sentences` table."""

    id: int
    session_id: int
    topic: str
    text: str
    difficulty: Difficulty
    passed: int = 0
    wrong_words: str | None = None
    review_step: int | None = None
    next_review_at: str | None = None
    created_at: str

    @property
    def wrong_word_list(self) -> list[str]:
        return json.loads(self.wrong_words) if self.wrong_words else []


class CurrentPractice(BaseModel):
    """The sentence the student should read aloud now, and which try comes next."""

    sentence: SentenceRecord
    is_review: bool
    attempt: int
    max_attempts: int


class FullAttemptScore(BaseModel):
    """Word-level accuracy summary of one full reading of a practice sentence."""

    attempt: int
    checked_count: int
    wrong_count: int
    wrong_words: list[str] = Field(default_factory=list)

    @property
    def wrong_ratio(self) -> float:
        if self.checked_count <= 0:
            return 0.0
        return self.wrong_count / self.checked_count

    def within_try_3_limit(self, max_ratio: float = MAX_TRY_3_WRONG_RATIO) -> bool:
        if self.checked_count <= 0:
            return True
        return self.wrong_count <= self.checked_count * max_ratio


class AttemptOutcome(BaseModel):
    """Result of evaluating one spoken attempt against an active practice sentence."""

    sentence: SentenceRecord
    attempt_number: int | None
    max_tries: int = MAX_SENTENCE_TRIES
    status: Literal["passed", "retry", "moved_to_review"]
    remaining_tries: int
    keep_practising: list[str] = Field(default_factory=list)


class ReviewOutcome(BaseModel):
    """Result of evaluating one spoken attempt against a due review flashcard."""

    sentence: SentenceRecord
    attempt_today: int
    max_attempts_per_day: int = MAX_REVIEW_ATTEMPTS_PER_DAY
    remaining_attempts_today: int
    passed: bool
    outcome: Literal["advanced", "completed", "retry", "stepped_back"]
    feedback: str
