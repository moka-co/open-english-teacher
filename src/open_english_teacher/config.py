from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, model_validator

Difficulty = Literal["easy", "medium", "hard"]
NativeLanguage = Literal["unspecified", "italian", "generic"]
DEFAULT_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"

ITALIAN_SPEAKER_ERRORS: tuple[str, ...] = (
    "/ɪ/ vs /iː/ vowel contrast (*ship* vs *sheep*, *live* vs *leave*)",
    "Voiceless /θ/ and voiced /ð/ dental fricatives (*think*, *thoroughly*, *this*, *weather*)",
    "Initial /h/ dropping or hyper-insertion (*house*, *hotel* vs silent *hour*, *honest*)",
    "Word-final vowel/schwa insertion after stop consonants (*book*, *stop*, *worked*)",
    "/ʌ/, /æ/, and /ɑː/ distinctions (*cup*, *cat*, *calm*)",
    (
        "Silent letters and schwa /ə/ reduction in unstressed syllables "
        "(*comfortable*, *island*, *schedule* /ʃɛdjuːl/)"
    ),
    (
        "Non-rhotic Southern British /r/ (silent unless followed by a vowel, "
        "as in *car*, *work*, *hard*)"
    ),
)


def format_native_language_guidance(native_language: NativeLanguage) -> str:
    """Return optional native-language pronunciation guidance for the tutor prompt."""
    if native_language != "italian":
        return ""
    bullets = "\n".join(f"- {item}" for item in ITALIAN_SPEAKER_ERRORS)
    return (
        "## Native-Language Focus (Italian Speaker)\n"
        "The student's native language is Italian. Use these typical Italian-speaker "
        "British English challenges to tailor practice tips, pronunciation explanations, "
        "and hard exercises:\n"
        f"{bullets}\n"
        "The `Pronunciation check` block remains the sole evidence for judging what the "
        "student actually pronounced."
    )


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
    reset_pin: str | None = None

    @property
    def sentences_per_topic(self) -> int:
        return self.difficulty_split.total

    def load_themes(self) -> tuple[str, ...]:
        return load_themes(self.themes_path)


DEFAULT_DIFFICULTY_SPLIT = DifficultySplit()
DEFAULT_SETTINGS = Settings()


def get_reset_pin(
    settings: Settings = DEFAULT_SETTINGS,
    *,
    env_path: Path | None = DEFAULT_ENV_PATH,
) -> str | None:
    """Return the configured RESET_PIN from settings, environment, or .env, or None."""
    if settings.reset_pin is not None:
        return settings.reset_pin.strip() or None
    if env_path is not None:
        load_dotenv(dotenv_path=env_path, override=False)
    return os.getenv("RESET_PIN", "").strip() or None
