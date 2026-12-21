import base64
from pathlib import Path

from open_english_teacher.voice.messages import build_audio_human_message
from open_english_teacher.voice.storage import save_audio_recording


def test_save_audio_recording_when_valid_wav_saves_file_and_returns_relative_path(
    tmp_path: Path,
) -> None:
    # Arrange
    wav_bytes = b"RIFF\x00\x00\x00\x00WAVEfmt "

    # Act
    rel_path = save_audio_recording(wav_bytes, data_dir=tmp_path)
    saved_file = tmp_path / rel_path

    # Assert
    assert rel_path.startswith("audio/")
    assert rel_path.endswith(".wav")
    assert "\\" not in rel_path
    assert saved_file.is_file()
    assert saved_file.read_bytes() == wav_bytes


def test_build_audio_human_message_when_called_creates_openrouter_input_audio_block() -> None:
    # Arrange
    wav_bytes = b"RIFFfakewav"
    prompt_text = "Listen to the student and reply."

    # Act
    msg = build_audio_human_message(wav_bytes, prompt_text=prompt_text)

    # Assert
    assert isinstance(msg.content, list)
    assert msg.content[0] == {"type": "text", "text": prompt_text}
    assert msg.content[1] == {
        "type": "input_audio",
        "input_audio": {
            "data": base64.b64encode(wav_bytes).decode("ascii"),
            "format": "wav",
        },
    }
