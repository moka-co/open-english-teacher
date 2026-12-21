"""Tests for the first-installation script. No command is ever run."""

import runpy
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "first_setup.py"


def _commands(root: Path) -> list[str]:
    build_steps = runpy.run_path(str(SCRIPT))["build_steps"]
    return [" ".join(command) for _, command, _ in build_steps(root, "py", "npm")]


def test_build_steps_fresh_clone_installs_packages_and_model(tmp_path):
    # Arrange
    root = tmp_path

    # Act
    commands = _commands(root)

    # Assert
    assert any("requirements-dev.txt" in command for command in commands)
    assert any("wav2vec2" in command for command in commands)
    assert "npm ci" in commands


def test_build_steps_without_dictionary_downloader_skips_it(tmp_path):
    # Arrange
    root = tmp_path

    # Act
    commands = _commands(root)

    # Assert
    assert not any("download_phonetic_assets" in command for command in commands)


def test_build_steps_with_dictionary_downloader_runs_it(tmp_path):
    # Arrange
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "download_phonetic_assets.py").touch()

    # Act
    commands = _commands(tmp_path)

    # Assert
    assert any("download_phonetic_assets.py" in command for command in commands)
