"""WAV audio validation and silence trimming using Python standard library."""

import io
import struct
import wave


class InvalidAudioError(ValueError):
    """Raised when uploaded audio is malformed, unsupported, or completely silent."""


def trim_wav_silence(
    wav_bytes: bytes,
    *,
    amplitude_threshold: int = 400,
    padding_ms: int = 120,
) -> bytes:
    """Validate 16-bit PCM WAV bytes and trim leading/trailing silence with padding."""
    if not wav_bytes:
        raise InvalidAudioError("Audio payload is empty.")

    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            sample_rate = wf.getframerate()
            nframes = wf.getnframes()
            comptype = wf.getcomptype()
            raw_frames = wf.readframes(nframes)
    except (wave.Error, EOFError, struct.error) as exc:
        raise InvalidAudioError(f"Malformed WAV audio: {exc}") from exc

    if comptype != "NONE":
        raise InvalidAudioError(f"Unsupported WAV compression: {comptype}.")
    if sampwidth != 2:
        raise InvalidAudioError("Only 16-bit PCM WAV audio is supported.")
    if channels < 1 or sample_rate < 1 or nframes < 1:
        raise InvalidAudioError("WAV audio contains no playable frames.")

    expected_bytes = nframes * channels * sampwidth
    if len(raw_frames) < expected_bytes:
        raise InvalidAudioError("WAV audio frames are truncated.")

    samples = struct.unpack(f"<{nframes * channels}h", raw_frames[:expected_bytes])

    first_active: int | None = None
    last_active: int | None = None
    for frame_idx in range(nframes):
        offset = frame_idx * channels
        peak = max(abs(samples[offset + ch]) for ch in range(channels))
        if peak >= amplitude_threshold:
            if first_active is None:
                first_active = frame_idx
            last_active = frame_idx

    if first_active is None or last_active is None:
        raise InvalidAudioError("Audio recording is silent or below the volume threshold.")

    padding_frames = max(0, int(sample_rate * padding_ms / 1000))
    start_frame = max(0, first_active - padding_frames)
    end_frame = min(nframes - 1, last_active + padding_frames)

    trimmed_samples = samples[start_frame * channels : (end_frame + 1) * channels]
    trimmed_raw = struct.pack(f"<{len(trimmed_samples)}h", *trimmed_samples)

    out_buf = io.BytesIO()
    with wave.open(out_buf, "wb") as out_wf:
        out_wf.setnchannels(channels)
        out_wf.setsampwidth(2)
        out_wf.setframerate(sample_rate)
        out_wf.writeframes(trimmed_raw)
    return out_buf.getvalue()
