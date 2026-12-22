"""Pydantic models for structured JSONL log events."""

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    """Return the current UTC timestamp in ISO-8601 format with a trailing Z."""
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class UserActionEvent(BaseModel):
    """Logged whenever the user performs an action in the UI or API."""

    event_type: Literal["user-action"] = "user-action"
    action: str
    session_id: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=utc_now_iso)


class AgentCallEvent(BaseModel):
    """Logged for each LLM / LangGraph agent invocation."""

    event_type: Literal["agent-call"] = "agent-call"
    session_id: int | None = None
    model: str
    input_messages: list[dict[str, Any]]
    reply: str
    cot: str | None = None
    duration_ms: float
    timestamp: str = Field(default_factory=utc_now_iso)


class WordPerformanceEvent(BaseModel):
    """Logged when a spoken sentence is scored per word."""

    event_type: Literal["word-performance"] = "word-performance"
    session_id: int | None = None
    sentence: str
    word_scores: dict[str, float]
    audio_path: str | None = None
    sentence_id: int | None = None
    topic: str | None = None
    attempt: int | None = None
    source: Literal["practice", "review"] | None = None
    timestamp: str = Field(default_factory=utc_now_iso)
