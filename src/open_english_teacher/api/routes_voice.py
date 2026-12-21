"""Voice chat route for spoken WAV audio turns."""

import base64
import binascii
import logging
import re
from collections.abc import Callable
from pathlib import Path
from time import perf_counter

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from langgraph.graph.state import CompiledStateGraph

from open_english_teacher.api.errors import (
    extract_reasoning_text,
    extract_reply_text,
    raise_chat_http_error,
    to_langchain_messages,
)
from open_english_teacher.api.schemas import (
    VoiceChatRequest,
    VoiceChatResponse,
    VoiceTranscribeRequest,
    VoiceTranscribeResponse,
)
from open_english_teacher.logging import (
    AgentCallEvent,
    EventLogger,
    UserActionEvent,
    WordPerformanceEvent,
)
from open_english_teacher.prompts import load_prompt
from open_english_teacher.pronunciation import (
    PronunciationChecker,
    PronunciationReport,
    format_report,
)
from open_english_teacher.sessions import SessionStore
from open_english_teacher.voice.examples import split_examples
from open_english_teacher.voice.messages import build_audio_human_message
from open_english_teacher.voice.storage import find_recording, save_audio_recording
from open_english_teacher.voice.transcription import SpokenTranscriber
from open_english_teacher.voice.tts import (
    InvalidPronunciationTextError,
    PronunciationAudioCache,
    SpeechSynthesisError,
    SpeechSynthesizer,
    normalize_pronunciation_text,
)
from open_english_teacher.voice.wav_audio import InvalidAudioError, trim_wav_silence

logger = logging.getLogger(__name__)

# Matches the placeholder the chat thread shows for a spoken turn.
VOICE_MESSAGE_TEXT = "🎤 Voice message"

# The first line prompts/voice_turn.md asks the model to write.
TRANSCRIPT_LINE = re.compile(r'\A\**Transcript:\**\s*["“](.+)["”]\**[ \t]*$', re.MULTILINE)


def split_transcript(reply: str) -> tuple[str | None, str]:
    """Separate what the student said from the tutor's feedback."""
    match = TRANSCRIPT_LINE.match(reply)
    feedback = reply[match.end() :].strip() if match else ""
    if not feedback:
        return None, reply
    return match.group(1).strip(), feedback


def decode_recording(audio_base64: str) -> bytes:
    """Decode and trim a base64 WAV, raising 400 if it is unusable."""
    try:
        raw_wav = base64.b64decode(audio_base64, validate=True)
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
    return trimmed_wav


def create_voice_router(
    *,
    get_graph: Callable[[], CompiledStateGraph],
    model_name: str,
    data_dir: Path | str,
    event_logger: EventLogger,
    session_store: SessionStore,
    pronunciation_checker: PronunciationChecker | None = None,
    spoken_transcriber: SpokenTranscriber | None = None,
    speech_synthesizer: SpeechSynthesizer | None = None,
) -> APIRouter:
    """Create the router for multimodal voice chat endpoints."""
    router = APIRouter()
    pronunciation_cache = PronunciationAudioCache(
        data_dir=data_dir,
        synthesizer=speech_synthesizer,
    )

    @router.post("/api/voice/transcribe", response_model=VoiceTranscribeResponse)
    def voice_transcribe(request: VoiceTranscribeRequest) -> VoiceTranscribeResponse:
        """Transcribe a recording quickly. The chat turn works without it, so never fail."""
        trimmed_wav = decode_recording(request.audio_base64)
        if spoken_transcriber is None:
            return VoiceTranscribeResponse()
        try:
            transcript = spoken_transcriber.transcribe(trimmed_wav)
        except Exception as exc:
            logger.warning("Quick transcript unavailable: %s", exc)
            return VoiceTranscribeResponse()
        return VoiceTranscribeResponse(transcript=transcript or None)

    @router.get("/api/voice/recordings/{filename}", response_class=FileResponse)
    def voice_recording(filename: str) -> FileResponse:
        """Send back one of the student's own recordings so they can replay it."""
        path = find_recording(filename, data_dir=data_dir)
        if path is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "message": "That recording is no longer available.",
                    "tip": "Record the sentence again to listen to it.",
                },
            )
        return FileResponse(path, media_type="audio/wav")

    @router.get("/api/voice/pronounce", response_class=FileResponse)
    def voice_pronounce(text: str = "", session_id: int | None = None) -> FileResponse:
        """Return British English MP3 audio for a target word or practice phrase."""
        try:
            _, normalized_text = normalize_pronunciation_text(text)
            mp3_path, kind, cached = pronunciation_cache.get_or_create(text)
        except InvalidPronunciationTextError as exc:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": str(exc),
                    "tip": (
                        "Provide an English word or short practice phrase (up to 300 characters)."
                    ),
                },
            ) from exc
        except SpeechSynthesisError as exc:
            raise HTTPException(
                status_code=503,
                detail={
                    "message": "Pronunciation audio is not available right now.",
                    "tip": "Check your internet connection or TTS setup and try again.",
                },
            ) from exc

        event_logger.log_user_action(
            UserActionEvent(
                action="pronunciation_example_played",
                session_id=session_id,
                metadata={"text": normalized_text, "kind": kind, "cached": cached},
            )
        )
        return FileResponse(mp3_path, media_type="audio/mpeg")

    @router.post("/api/voice/chat", response_model=VoiceChatResponse)
    def voice_chat(request: VoiceChatRequest) -> VoiceChatResponse:
        """Decode, trim, store, and send spoken WAV audio to the tutor graph."""
        trimmed_wav = decode_recording(request.audio_base64)

        audio_path = save_audio_recording(trimmed_wav, data_dir=data_dir)
        report = PronunciationReport(status="unavailable")
        if pronunciation_checker is not None:
            tutor_message = next(
                (m.content for m in reversed(request.messages) if m.role == "assistant"), None
            )
            report = pronunciation_checker.check(trimmed_wav, tutor_message=tutor_message)
        if report.status == "checked":
            event_logger.log_word_performance(
                WordPerformanceEvent(
                    session_id=request.session_id,
                    sentence=report.sentence,
                    # Keyed by position too, so a repeated word keeps both scores.
                    word_scores={
                        f"{position}:{score.word}": score.error
                        for position, score in enumerate(report.words, start=1)
                        if score.error is not None
                    },
                    audio_path=audio_path,
                )
            )

        voice_prompt = load_prompt("voice_turn", level="B2 First")
        voice_prompt = f"{voice_prompt}\n\n{format_report(report)}"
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

        reply_text, examples = split_examples(reply_text)
        transcript, reply_text = split_transcript(reply_text)

        if session_id is not None:
            user_text = f"🎤 {transcript}" if transcript else VOICE_MESSAGE_TEXT
            session_store.append_message(session_id, "user", user_text, audio_path=audio_path)
            if reply_text:
                session_store.append_message(
                    session_id, "assistant", reply_text, examples=examples or None
                )

        return VoiceChatResponse(
            reply=reply_text,
            transcript=transcript,
            audio_path=audio_path,
            model=model_name,
            pronunciation_status=report.status,
            words=report.words,
            examples=examples or None,
        )

    return router
