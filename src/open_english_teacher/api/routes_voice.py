"""Voice chat route for spoken WAV audio turns."""

import base64
import binascii
from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter, HTTPException
from langgraph.graph.state import CompiledStateGraph

from open_english_teacher.api.errors import (
    extract_reply_text,
    raise_chat_http_error,
    to_langchain_messages,
)
from open_english_teacher.api.schemas import VoiceChatRequest, VoiceChatResponse
from open_english_teacher.prompts import load_prompt
from open_english_teacher.voice.messages import build_audio_human_message
from open_english_teacher.voice.storage import save_audio_recording
from open_english_teacher.voice.wav_audio import InvalidAudioError, trim_wav_silence


def create_voice_router(
    get_graph: Callable[[], CompiledStateGraph],
    model_name: str,
    data_dir: Path,
) -> APIRouter:
    """Create the router for multimodal voice chat endpoints."""
    router = APIRouter()

    @router.post("/api/voice/chat", response_model=VoiceChatResponse)
    def voice_chat(request: VoiceChatRequest) -> VoiceChatResponse:
        """Decode, trim, store, and send spoken WAV audio to the tutor graph."""
        try:
            raw_wav = base64.b64decode(request.audio_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": "Invalid base64 audio payload.",
                    "tip": "Re-record your message and try sending it again.",
                },
            ) from exc

        try:
            trimmed_wav = trim_wav_silence(raw_wav)
        except InvalidAudioError as exc:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": str(exc),
                    "tip": "Speak clearly into your microphone and try recording again.",
                },
            ) from exc

        audio_path = save_audio_recording(trimmed_wav, data_dir=data_dir)
        voice_prompt = load_prompt("voice_turn", level="B2 First")
        audio_message = build_audio_human_message(trimmed_wav, prompt_text=voice_prompt)
        history_messages = to_langchain_messages(request.messages)

        try:
            graph = get_graph()
            result = graph.invoke({"messages": [*history_messages, audio_message]})
        except Exception as exc:
            raise_chat_http_error(exc)

        messages = result.get("messages", [])
        reply_text = extract_reply_text(messages[-1].content) if messages else ""
        return VoiceChatResponse(reply=reply_text, audio_path=audio_path, model=model_name)

    return router
