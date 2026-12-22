from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Difficulty = Literal["easy", "medium", "hard"]

DEFAULT_THEMES_PATH = Path(__file__).resolve().parents[2] / "plans" / "b2_themes.json"
DEFAULT_WRONG_WORD_THRESHOLD = 0.25


class DifficultySplit(BaseModel):
    """Per-topic sentence counts across easy, medium, and hard difficulties."""

    model_config = ConfigDict(frozen=True)

    easy: int = Field(default=10, ge=0)
    medium: int = Field(default=20, ge=0)
    hard: int = Field(default=30, ge=0)

    @model_validator(mode="after")
    def _validate_non_empty_total(self) -> DifficultySplit:
        if self.total < 1:
            raise ValueError("Difficulty split total must be at least 1.")
        return self

    @property
    def total(self) -> int:
        return self.easy + self.medium + self.hard

    def as_dict(self) -> dict[Difficulty, int]:
        return {"easy": self.easy, "medium": self.medium, "hard": self.hard}


def load_themes(path: Path | str = DEFAULT_THEMES_PATH) -> tuple[str, ...]:
    """Load and validate the ordered B2 First theme list from JSON."""
    theme_file = Path(path)
    if not theme_file.is_file():
        raise FileNotFoundError(f"Theme plan file not found: {theme_file}")

    data = json.loads(theme_file.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("themes"), list):
        raise ValueError("Theme plan JSON must be an object with a 'themes' list.")

    cleaned: list[str] = []
    seen: set[str] = set()
    for item in data["themes"]:
        if not isinstance(item, str):
            raise ValueError("Each theme must be a string.")
        theme = item.strip()
        if not theme:
            raise ValueError("Themes must not be empty.")
        if theme in seen:
            raise ValueError(f"Duplicate theme found: {theme!r}")
        seen.add(theme)
        cleaned.append(theme)

    if not cleaned:
        raise ValueError("Theme list must not be empty.")

    return tuple(cleaned)


class Settings(BaseModel):
    """Central MVP configuration for pronunciation thresholds and study plan defaults."""

    model_config = ConfigDict(frozen=True)

    wrong_word_threshold: float = Field(default=DEFAULT_WRONG_WORD_THRESHOLD, ge=0.0, le=1.0)
    difficulty_split: DifficultySplit = DifficultySplit()
    themes_path: Path = DEFAULT_THEMES_PATH

    @property
    def sentences_per_topic(self) -> int:
        return self.difficulty_split.total

    def load_themes(self) -> tuple[str, ...]:
        return load_themes(self.themes_path)


DEFAULT_DIFFICULTY_SPLIT = DifficultySplit()
DEFAULT_SETTINGS = Settings()
