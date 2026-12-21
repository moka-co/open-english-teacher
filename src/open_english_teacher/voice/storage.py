"""Disk storage helpers for recorded student audio."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4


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
