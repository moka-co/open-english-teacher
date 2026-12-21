import io
import struct
import wave

import pytest

from open_english_teacher.voice.wav_audio import InvalidAudioError, trim_wav_silence


def _make_wav(
    samples: list[int],
    *,
    sample_rate: int = 16000,
    channels: int = 1,
    sampwidth: int = 2,
) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sampwidth)
        wf.setframerate(sample_rate)
        if sampwidth == 2:
            frames = struct.pack(f"<{len(samples)}h", *samples)
        elif sampwidth == 1:
            frames = struct.pack(f"<{len(samples)}B", *samples)
        else:
            raise ValueError(f"Unsupported test sampwidth: {sampwidth}")
        wf.writeframes(frames)
    return buf.getvalue()


def _read_wav_samples(wav_bytes: bytes) -> tuple[list[int], int]:
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        rate = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)
        channels = wf.getnchannels()
        samples = list(struct.unpack(f"<{nframes * channels}h", raw))
        return samples, rate


def test_trim_wav_silence_when_leading_and_trailing_silence_present_trims_with_padding() -> None:
    # Arrange
    sample_rate = 1000  # 1 sample = 1 ms for simple assertions
    leading_silence = [0] * 500
    speech = [2000, -2500, 3000, -1800, 2200]
    trailing_silence = [0] * 500
    wav_bytes = _make_wav(leading_silence + speech + trailing_silence, sample_rate=sample_rate)

    # Act
    trimmed_bytes = trim_wav_silence(wav_bytes, amplitude_threshold=400, padding_ms=50)
    trimmed_samples, out_rate = _read_wav_samples(trimmed_bytes)

    # Assert
    assert out_rate == sample_rate
    # 50 ms padding on each side + 5 speech samples = 105 samples
    assert len(trimmed_samples) == 105
    assert trimmed_samples[50:55] == speech


def test_trim_wav_silence_when_all_frames_silent_raises_invalid_audio_error() -> None:
    # Arrange
    silent_wav = _make_wav([100, -150, 0, 200, -50], sample_rate=16000)

    # Act & Assert
    with pytest.raises(InvalidAudioError, match="silent"):
        trim_wav_silence(silent_wav, amplitude_threshold=400)


def test_trim_wav_silence_when_malformed_bytes_raises_invalid_audio_error() -> None:
    # Arrange
    bad_bytes = b"not-a-valid-wav-file"

    # Act & Assert
    with pytest.raises(InvalidAudioError):
        trim_wav_silence(bad_bytes)


def test_trim_wav_silence_when_unsupported_sample_width_raises_invalid_audio_error() -> None:
    # Arrange
    wav_8bit = _make_wav([128, 200, 128], sample_rate=16000, sampwidth=1)

    # Act & Assert
    with pytest.raises(InvalidAudioError, match="16-bit"):
        trim_wav_silence(wav_8bit)


def test_trim_wav_silence_when_empty_frames_raises_invalid_audio_error() -> None:
    # Arrange
    empty_wav = _make_wav([], sample_rate=16000)

    # Act & Assert
    with pytest.raises(InvalidAudioError):
        trim_wav_silence(empty_wav)
