from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar

from langchain_core.tools import BaseTool, tool

from open_english_teacher.config import Difficulty
from open_english_teacher.practice.service import PracticeService
from open_english_teacher.voice.tts import PronunciationAudioCache

_CURRENT_SESSION_ID: ContextVar[int | None] = ContextVar("current_session_id", default=None)
_PREFERRED_TOPIC: ContextVar[str | None] = ContextVar("preferred_topic", default=None)
_PREFERRED_DIFFICULTY: ContextVar[Difficulty | None] = ContextVar(
    "preferred_difficulty", default=None
)
_FOCUS_WORDS: ContextVar[tuple[str, ...]] = ContextVar("focus_words", default=())


@contextmanager
def bind_session_id(
    session_id: int | None,
    *,
    topic: str | None = None,
    difficulty: Difficulty | None = None,
    focus_words: Sequence[str] = (),
) -> Iterator[None]:
    """Bind the active session_id and selector preferences for LangGraph tool calls."""
    session_token = _CURRENT_SESSION_ID.set(session_id)
    topic_token = _PREFERRED_TOPIC.set(topic)
    difficulty_token = _PREFERRED_DIFFICULTY.set(difficulty)
    focus_token = _FOCUS_WORDS.set(tuple(focus_words))
    try:
        yield
    finally:
        _FOCUS_WORDS.reset(focus_token)
        _PREFERRED_DIFFICULTY.reset(difficulty_token)
        _PREFERRED_TOPIC.reset(topic_token)
        _CURRENT_SESSION_ID.reset(session_token)


def create_generate_exercise_phrase_tool(
    practice_service: PracticeService,
    *,
    level: str = "B2 First",
    pronunciation_cache: PronunciationAudioCache | None = None,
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
            effective_topic = _PREFERRED_TOPIC.get() or topic
            effective_difficulty = _PREFERRED_DIFFICULTY.get() or difficulty
            record, is_review = practice_service.next_exercise_sentence(
                session_id=_CURRENT_SESSION_ID.get(),
                topic=effective_topic,
                difficulty=effective_difficulty,
                level=level,
                focus_words=_FOCUS_WORDS.get(),
            )
        except ValueError as exc:
            return str(exc)
        if pronunciation_cache is not None:
            pronunciation_cache.preload([record.text])
        prefix = "Review: true\n" if is_review else ""
        return (
            f"{prefix}Topic: {record.topic} | Difficulty: {record.difficulty}\n"
            f"Sentence: {record.text}"
        )

    return generate_exercise_phrase
