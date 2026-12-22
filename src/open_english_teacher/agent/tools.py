from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from langchain_core.tools import BaseTool, tool

from open_english_teacher.config import Difficulty
from open_english_teacher.practice.service import PracticeService

_CURRENT_SESSION_ID: ContextVar[int | None] = ContextVar("current_session_id", default=None)


@contextmanager
def bind_session_id(session_id: int | None) -> Iterator[None]:
    """Bind the active session_id for LangGraph tool calls in the current context."""
    token = _CURRENT_SESSION_ID.set(session_id)
    try:
        yield
    finally:
        _CURRENT_SESSION_ID.reset(token)


def create_generate_exercise_phrase_tool(
    practice_service: PracticeService,
    *,
    level: str = "B2 First",
) -> BaseTool:
    """Create the LangGraph tool that generates and persists a practice sentence."""

    @tool("generate_exercise_phrase")
    def generate_exercise_phrase(
        difficulty: Difficulty | None = None,
        topic: str | None = None,
    ) -> str:
        """Generate and save a new British English pronunciation practice sentence.

        Call this tool whenever proposing a new practice sentence for the student to read aloud.
        Pass `difficulty` ("easy", "medium", or "hard") if the student requested one, and/or
        `topic` (one of the B2 themes) if requested; omit either to let the study plan choose.
        """
        try:
            record = practice_service.generate_and_save_sentence(
                session_id=_CURRENT_SESSION_ID.get(),
                topic=topic,
                difficulty=difficulty,
                level=level,
            )
        except ValueError as exc:
            return str(exc)
        return f"Topic: {record.topic} | Difficulty: {record.difficulty}\nSentence: {record.text}"

    return generate_exercise_phrase
