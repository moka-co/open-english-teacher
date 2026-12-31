"""Data models for the result of a pronunciation check."""

from typing import Literal

from pydantic import BaseModel, Field


class WordScore(BaseModel):
    """Score for one word. `error` is None when the word could not be checked."""

    word: str
    error: float | None
    wrong: bool
    expected: str
    heard: str
    # The symbols exactly as the phonetic model gave them, kept in the logs.
    model_heard: str = ""
    # What to play instead of the word alone: "a" by itself is read as the letter.
    example: str | None = None


class PronunciationReport(BaseModel):
    """Per-word result of one recording, or the reason there is none."""

    status: Literal["checked", "no_english", "unavailable"]
    sentence: str = ""
    words: list[WordScore] = Field(default_factory=list)
