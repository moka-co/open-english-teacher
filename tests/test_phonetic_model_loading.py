"""The phonetic model must load from disk without contacting Hugging Face."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from open_english_teacher.pronunciation.recognizer import Wav2Vec2PhonemeRecognizer


def test_warmup_when_model_is_saved_loads_it_by_local_folder_not_by_hub_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    (tmp_path / "vocab.json").write_text('{"<pad>": 0, "w": 1}', encoding="utf-8")
    hub_calls: list[bool] = []
    loaded_from: list[str] = []

    def fake_download(repo: str, filename: str, *, local_files_only: bool) -> str:
        hub_calls.append(local_files_only)
        return str(tmp_path / filename)

    def fake_load(source: str | Path, **kwargs: object) -> SimpleNamespace:
        loaded_from.append(str(source))
        return SimpleNamespace(eval=lambda: None)

    loader = SimpleNamespace(from_pretrained=fake_load)
    monkeypatch.setitem(
        sys.modules, "huggingface_hub", SimpleNamespace(hf_hub_download=fake_download)
    )
    monkeypatch.setitem(
        sys.modules,
        "transformers",
        SimpleNamespace(AutoFeatureExtractor=loader, Wav2Vec2ForCTC=loader),
    )

    # Act
    Wav2Vec2PhonemeRecognizer().warmup()

    # Assert
    assert hub_calls == [True]
    assert loaded_from == [str(tmp_path), str(tmp_path)]
