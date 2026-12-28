from pathlib import Path

import pytest

from open_english_teacher.prompts import load_prompt


def test_load_prompt_when_template_exists_renders_variables(tmp_path: Path) -> None:
    # Arrange
    prompt_file = tmp_path / "sample.md"
    prompt_file.write_text(
        'Target level: {level}\nExample JSON: {"ok": true}\n',
        encoding="utf-8",
    )

    # Act
    rendered = load_prompt("sample", prompts_dir=tmp_path, level="B2 First")

    # Assert
    assert "Target level: B2 First" in rendered
    assert '{"ok": true}' in rendered


def test_load_prompt_when_file_missing_raises_file_not_found(tmp_path: Path) -> None:
    # Arrange
    missing_name = "does_not_exist"

    # Act & Assert
    with pytest.raises(FileNotFoundError):
        load_prompt(missing_name, prompts_dir=tmp_path)


def test_load_prompt_when_default_tutor_system_loaded_contains_cambridge_level() -> None:
    # Arrange
    level = "B2 First"

    # Act
    rendered = load_prompt("tutor_system", level=level)

    # Assert
    assert "B2 First" in rendered
    assert "British" in rendered


def test_load_prompt_when_tutor_system_loaded_includes_goal_and_restrictions() -> None:
    # Arrange
    level = "B2 First"

    # Act
    rendered = load_prompt("tutor_system", level=level)
    lowered = rendered.lower()

    # Assert
    assert "B2 First" in rendered
    assert "learning english" in lowered
    assert "phrase" in lowered
    assert "out loud" in lowered


def test_load_prompt_when_voice_turn_loaded_includes_transcript_instruction() -> None:
    # Arrange
    level = "B2 First"

    # Act
    rendered = load_prompt("voice_turn", level=level)

    # Assert
    assert "B2 First" in rendered
    assert "Transcript:" in rendered


def test_load_prompt_when_tutor_system_loaded_replies_in_student_language() -> None:
    # Arrange
    level = "B2 First"

    # Act
    rendered = load_prompt("tutor_system", level=level)

    # Assert
    assert "language of the student's latest message" in rendered
    assert "Italian" in rendered


def test_load_prompt_when_tutor_system_loaded_opens_relaxed_then_turns_stricter() -> None:
    # Arrange
    level = "B2 First"

    # Act
    rendered = load_prompt("tutor_system", level=level)

    # Assert
    assert "First two exchanges" in rendered
    assert "From the third exchange" in rendered


def test_load_prompt_when_tutor_system_loaded_includes_examples_instruction() -> None:
    # Arrange
    level = "B2 First"

    # Act
    rendered = load_prompt("tutor_system", level=level)

    # Assert
    assert "Spoken Pronunciation Examples" in rendered
    assert "Examples:" in rendered
    assert "5" in rendered


def test_load_prompt_when_tutor_system_loaded_hides_try_counts_and_asks_first() -> None:
    # Arrange
    level = "B2 First"

    # Act
    rendered = load_prompt("tutor_system", level=level)
    lowered = rendered.lower()

    # Assert
    assert "never announce attempt numbers" in lowered
    assert "how many tries remain" in lowered
    assert "saved for review" in lowered
    assert "wait for their reply before calling `generate_exercise_phrase`" in lowered
