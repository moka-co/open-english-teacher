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
            params = wf.getparams()
            raw_frames = wf.readframes(params.nframes)
    except (wave.Error, EOFError, struct.error) as exc:
        raise InvalidAudioError(f"Malformed WAV audio: {exc}") from exc

    channels, nframes = params.nchannels, params.nframes
    if params.sampwidth != 2:
        raise InvalidAudioError("Only 16-bit PCM WAV audio is supported.")
    if params.framerate < 1 or nframes < 1:
        raise InvalidAudioError("WAV audio contains no playable frames.")
    if len(raw_frames) < nframes * channels * 2:
        raise InvalidAudioError("WAV audio frames are truncated.")

    samples = struct.unpack(f"<{nframes * channels}h", raw_frames)
    active = [i // channels for i, value in enumerate(samples) if abs(value) >= amplitude_threshold]
    if not active:
        raise InvalidAudioError("Audio recording is silent or below the volume threshold.")

    padding_frames = max(0, int(params.framerate * padding_ms / 1000))
    start_frame = max(0, active[0] - padding_frames)
    end_frame = active[-1] + padding_frames + 1
    frame_size = channels * 2

    out_buf = io.BytesIO()
    with wave.open(out_buf, "wb") as out_wf:
        out_wf.setparams(params)
        out_wf.writeframes(raw_frames[start_frame * frame_size : end_frame * frame_size])
    return out_buf.getvalue()
