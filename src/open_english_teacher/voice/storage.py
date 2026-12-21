"""Disk storage helpers for recorded student audio."""

import re
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

# The only names save_audio_recording produces, so nothing else can be requested.
RECORDING_NAME = re.compile(r"\d{8}T\d{6}Z_[0-9a-f]{8}\.wav")


def save_audio_recording(wav_bytes: bytes, *, data_dir: Path = Path("data")) -> str:
    """Save WAV bytes under `<data_dir>/audio/` and return the `data/`-relative POSIX path."""
    audio_dir = Path(data_dir) / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    unique_id = uuid4().hex[:8]
    filename = f"{timestamp}_{unique_id}.wav"
    target_path = audio_dir / filename
    target_path.write_bytes(wav_bytes)
    return f"audio/{filename}"


def find_recording(filename: str, *, data_dir: Path = Path("data")) -> Path | None:
    """Return the path of a saved recording, or None if there is no such recording."""
    if not RECORDING_NAME.fullmatch(filename):
        return None
    path = Path(data_dir) / "audio" / filename
    return path if path.is_file() else None
