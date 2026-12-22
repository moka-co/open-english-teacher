from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel

from open_english_teacher.config import Difficulty

MAX_SENTENCE_TRIES = 3
FIRST_REVIEW_HOURS = 24
RECENT_SENTENCES_LIMIT = 20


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


class AttemptOutcome(BaseModel):
    """Result of evaluating one spoken attempt against an active practice sentence."""

    sentence: SentenceRecord
    attempt_number: int
    max_tries: int = MAX_SENTENCE_TRIES
    status: Literal["passed", "retry", "moved_to_review"]
    remaining_tries: int
