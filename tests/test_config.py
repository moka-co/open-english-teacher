import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from open_english_teacher.config import (
    DEFAULT_SETTINGS,
    DifficultySplit,
    Settings,
    load_themes,
)

EXPECTED_B2_THEMES = (
    "travel and holidays",
    "work and jobs",
    "education and learning",
    "health and fitness",
    "food and cooking",
    "sport",
    "technology",
    "the environment",
    "media and entertainment",
    "shopping and money",
    "family and relationships",
    "home and city life",
    "science",
    "culture and the arts",
)


def test_load_themes_when_default_file_used_returns_fourteen_b2_themes() -> None:
    # Arrange
    expected = EXPECTED_B2_THEMES

    # Act
    themes = load_themes()

    # Assert
    assert isinstance(themes, tuple)
    assert len(themes) == 14
    assert themes == expected


def test_load_themes_when_file_missing_raises_file_not_found_error(tmp_path: Path) -> None:
    # Arrange
    missing_path = tmp_path / "missing.json"

    # Act & Assert
    with pytest.raises(FileNotFoundError):
        load_themes(missing_path)


@pytest.mark.parametrize(
    "payload",
    [
        {"themes": []},
        {"themes": ["sport", "  "]},
        {"themes": ["sport", "sport"]},
    ],
)
def test_load_themes_when_themes_empty_or_duplicate_raises_value_error(
    tmp_path: Path,
    payload: dict[str, list[str]],
) -> None:
    # Arrange
    theme_file = tmp_path / "themes.json"
    theme_file.write_text(json.dumps(payload), encoding="utf-8")

    # Act & Assert
    with pytest.raises(ValueError):
        load_themes(theme_file)


def test_settings_when_default_created_exposes_threshold_and_difficulty_split() -> None:
    # Arrange & Act
    settings = Settings()

    # Assert
    assert settings == DEFAULT_SETTINGS
    assert settings.wrong_word_threshold == 0.25
    assert settings.difficulty_split.easy == 10
    assert settings.difficulty_split.medium == 20
    assert settings.difficulty_split.hard == 30
    assert settings.difficulty_split.total == 60
    assert settings.difficulty_split.as_dict() == {"easy": 10, "medium": 20, "hard": 30}
    assert settings.sentences_per_topic == 60
    assert settings.load_themes() == load_themes()


@pytest.mark.parametrize("threshold", [-0.01, 1.01])
def test_settings_when_threshold_out_of_unit_interval_raises_validation_error(
    threshold: float,
) -> None:
    # Arrange & Act & Assert
    with pytest.raises(ValidationError):
        Settings(wrong_word_threshold=threshold)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"easy": -1},
        {"medium": -1},
        {"hard": -1},
        {"easy": 0, "medium": 0, "hard": 0},
    ],
)
def test_difficulty_split_when_negative_or_all_zero_raises_validation_error(
    kwargs: dict[str, int],
) -> None:
    # Arrange & Act & Assert
    with pytest.raises(ValidationError):
        DifficultySplit(**kwargs)
