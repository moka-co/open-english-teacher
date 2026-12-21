"""Voice chat route for spoken WAV audio turns."""

import base64
import binascii
from collections.abc import Callable
from pathlib import Path
from time import perf_counter

from fastapi import APIRouter, HTTPException
from langgraph.graph.state import CompiledStateGraph

from open_english_teacher.api.errors import (
    extract_reasoning_text,
    extract_reply_text,
    raise_chat_http_error,
    to_langchain_messages,
)
from open_english_teacher.api.schemas import VoiceChatRequest, VoiceChatResponse
from open_english_teacher.logging import AgentCallEvent, EventLogger, UserActionEvent
from open_english_teacher.prompts import load_prompt
from open_english_teacher.sessions import SessionStore
from open_english_teacher.voice.messages import build_audio_human_message
from open_english_teacher.voice.storage import save_audio_recording
from open_english_teacher.voice.wav_audio import InvalidAudioError, trim_wav_silence

# Matches the placeholder the chat thread shows for a spoken turn.
VOICE_MESSAGE_TEXT = "🎤 Voice message"


def create_voice_router(
    *,
    get_graph: Callable[[], CompiledStateGraph],
    model_name: str,
    data_dir: Path | str,
    event_logger: EventLogger,
    session_store: SessionStore,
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
        session_id = request.session_id
        event_logger.log_user_action(
            UserActionEvent(
                action="voice_message_sent",
                session_id=session_id,
                metadata={"audio_path": audio_path},
            )
        )

        start = perf_counter()
        try:
            graph = get_graph()
            result = graph.invoke({"messages": [*history_messages, audio_message]})
        except Exception as exc:
            raise_chat_http_error(exc)

        elapsed_ms = round((perf_counter() - start) * 1000.0, 2)
        messages = result.get("messages", [])
        last_message = messages[-1] if messages else None
        reply_text = extract_reply_text(last_message.content) if last_message else ""
        event_logger.log_agent_call(
            AgentCallEvent(
                session_id=session_id,
                model=model_name,
                input_messages=[
                    *[item.model_dump() for item in request.messages],
                    {"role": "user", "content": VOICE_MESSAGE_TEXT, "audio_path": audio_path},
                ],
                reply=reply_text,
                cot=extract_reasoning_text(last_message),
                duration_ms=elapsed_ms,
            )
        )

        if session_id is not None:
            session_store.append_message(session_id, "user", VOICE_MESSAGE_TEXT)
            if reply_text:
                session_store.append_message(session_id, "assistant", reply_text)

        return VoiceChatResponse(reply=reply_text, audio_path=audio_path, model=model_name)

    return router
