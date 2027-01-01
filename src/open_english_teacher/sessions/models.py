"""Pydantic models for SQLite sessions and JSONL chat transcripts."""

from typing import Literal

from pydantic import BaseModel, Field, SerializerFunctionWrapHandler, model_serializer

from open_english_teacher.pronunciation.models import WordScore


class SessionRecord(BaseModel):
    """Row from the SQLite `sessions` table."""

    id: int
    user_id: int
    focus: str
    started_at: str
    ended_at: str | None = None
    new_words_learned: int = 0
    words_corrected: int = 0
    minutes_active: float | None = None


class SessionSummaryItem(BaseModel):
    """Summary of a conversation session shown in the sidebar."""

    id: int
    title: str
    topic: str | None = None
    started_at: str
    ended_at: str | None = None
    new_words_learned: int = 0
    words_corrected: int = 0
    minutes_active: float | None = None
    message_count: int = 0
    tutor_replied: bool = Field(default=False, exclude=True)


class SessionMessageItem(BaseModel):
    """Single message stored in a session's JSONL transcript."""

    role: Literal["user", "assistant"]
    content: str
    audio_path: str | None = None
    examples: list[str] | None = None
    words: list[WordScore] | None = None
    practice_passed: bool | None = None
    keep_practising: list[str] | None = None

    @model_serializer(mode="wrap")
    def _omit_missing_optional_fields(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, object]:
        return {key: value for key, value in handler(self).items() if value is not None}


class ActiveSessionPayload(BaseModel):
    """Payload returned for active/resumed/cleared/deleted session actions."""

    session: SessionSummaryItem
    messages: list[SessionMessageItem]
    sessions: list[SessionSummaryItem]
