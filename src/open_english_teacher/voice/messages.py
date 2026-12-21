"""Multimodal LangChain message builders for OpenRouter audio input."""

import base64

from langchain_core.messages import HumanMessage


def build_audio_human_message(wav_bytes: bytes, *, prompt_text: str) -> HumanMessage:
    """Build a HumanMessage containing text instructions and an OpenRouter WAV audio block."""
    b64_str = base64.b64encode(wav_bytes).decode("ascii")
    return HumanMessage(
        content=[
            {"type": "text", "text": prompt_text},
            {
                "type": "input_audio",
                "input_audio": {
                    "data": b64_str,
                    "format": "wav",
                },
            },
        ]
    )
