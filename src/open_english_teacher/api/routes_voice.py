"""Voice chat route for spoken WAV audio turns."""

import base64
import json
import logging
import re
from collections.abc import Callable, Iterator
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from langgraph.graph.state import CompiledStateGraph

from open_english_teacher.api.errors import (
    format_selector_hint,
    http_error,
    resolve_selected_topic,
    run_tutor_turn,
    to_langchain_messages,
)
from open_english_teacher.api.schemas import (
    VoiceChatRequest,
    VoiceChatResponse,
    VoiceTranscribeRequest,
    VoiceTranscribeResponse,
)
from open_english_teacher.config import DEFAULT_SETTINGS, Settings
from open_english_teacher.logging import EventLogger, UserActionEvent, WordPerformanceEvent
from open_english_teacher.practice import PracticeService, is_attempt_on_sentence
from open_english_teacher.prompts import load_prompt
from open_english_teacher.pronunciation import (
    PronunciationChecker,
    PronunciationReport,
    format_report,
    use_spoken_examples,
)
from open_english_teacher.sessions import SessionStore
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
from open_english_teacher.words import WordStore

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
    except ValueError as exc:
        tip = "Re-record your message and try sending it again."
        raise http_error(400, "Invalid base64 audio payload.", tip) from exc

    try:
        return trim_wav_silence(raw_wav)
    except InvalidAudioError as exc:
        tip = "Speak clearly into your microphone and try recording again."
        raise http_error(400, str(exc), tip) from exc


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
    practice_service: PracticeService | None = None,
    word_store: WordStore | None = None,
    settings: Settings = DEFAULT_SETTINGS,
    pronunciation_cache: PronunciationAudioCache | None = None,
) -> APIRouter:
    """Create the router for multimodal voice chat endpoints."""
    router = APIRouter()
    active_pronunciation_cache = (
        pronunciation_cache
        if pronunciation_cache is not None
        else PronunciationAudioCache(data_dir=data_dir, synthesizer=speech_synthesizer)
    )
    active_word_store = word_store if word_store is not None else WordStore(data_dir=data_dir)

    @router.post("/api/voice/transcribe")
    def voice_transcribe(request: VoiceTranscribeRequest) -> VoiceTranscribeResponse:
        """Transcribe a recording quickly. The chat turn works without it, so never fail."""
        trimmed_wav = decode_recording(request.audio_base64)
        transcript = None
        if spoken_transcriber is not None:
            try:
                transcript = spoken_transcriber.transcribe(trimmed_wav)
            except Exception as exc:
                logger.warning("Quick transcript unavailable: %s", exc)
        return VoiceTranscribeResponse(transcript=transcript or None)

    @router.get("/api/voice/recordings/{filename}", response_class=FileResponse)
    def voice_recording(filename: str) -> FileResponse:
        """Send back one of the student's own recordings so they can replay it."""
        path = find_recording(filename, data_dir=data_dir)
        if path is None:
            tip = "Record the sentence again to listen to it."
            raise http_error(404, "That recording is no longer available.", tip)
        return FileResponse(path, media_type="audio/wav")

    @router.get("/api/voice/pronounce", response_class=FileResponse)
    def voice_pronounce(text: str = "", session_id: int | None = None) -> FileResponse:
        """Return British English MP3 audio for a target word or practice phrase."""
        try:
            _, normalized_text = normalize_pronunciation_text(text)
            mp3_path, kind, cached = active_pronunciation_cache.get_or_create(text)
        except InvalidPronunciationTextError as exc:
            tip = "Provide an English word or short practice phrase (up to 300 characters)."
            raise http_error(400, str(exc), tip) from exc
        except SpeechSynthesisError as exc:
            tip = "Check your internet connection or TTS setup and try again."
            message = "Pronunciation audio is not available right now."
            raise http_error(503, message, tip) from exc

        event_logger.log_user_action(
            UserActionEvent(
                action="pronunciation_example_played",
                session_id=session_id,
                metadata={"text": normalized_text, "kind": kind, "cached": cached},
            )
        )
        return FileResponse(mp3_path, media_type="audio/mpeg")

    @router.post("/api/voice/chat", response_model=None)
    def voice_chat(request: VoiceChatRequest) -> VoiceChatResponse | StreamingResponse:
        """Decode, trim, store, and send spoken WAV audio to the tutor graph."""
        session_id = request.session_id
        selected_topic = resolve_selected_topic(request.topic, settings)
        trimmed_wav = decode_recording(request.audio_base64)

        def run_steps() -> Iterator[tuple[str, dict[str, object] | VoiceChatResponse]]:
            audio_path = save_audio_recording(trimmed_wav, data_dir=data_dir)
            yield "saved", {"type": "saved", "audio_path": audio_path}

            active_review_sentence = (
                practice_service.get_active_review_sentence(session_id)
                if practice_service is not None and session_id is not None
                else None
            )
            active_sentence = active_review_sentence or (
                practice_service.sentence_store.get_active_sentence(session_id)
                if practice_service is not None and session_id is not None
                else None
            )
            report = PronunciationReport(status="unavailable")
            if pronunciation_checker is not None:
                tutor_message = next(
                    (m.content for m in reversed(request.messages) if m.role == "assistant"), None
                )
                if tutor_message is None and active_sentence is not None:
                    tutor_message = active_sentence.text
                report = pronunciation_checker.check(
                    trimmed_wav,
                    tutor_message=tutor_message,
                    sentence=active_sentence.text if active_sentence is not None else None,
                )
            practice_note: str | None = None
            practice_passed: bool | None = None
            keep_practising: list[str] | None = None
            if report.status == "checked":
                active_word_store.record_scores(report.words, session_id=session_id)
                sentence_id_for_log: int | None = None
                topic_for_log: str | None = None
                attempt_for_log: int | None = None
                source_for_log: str | None = None
                if (
                    practice_service is not None
                    and session_id is not None
                    and active_review_sentence is not None
                    and is_attempt_on_sentence(active_review_sentence.text, report.words)
                ):
                    review_outcome = practice_service.evaluate_review_attempt(
                        sentence=active_review_sentence,
                        report=report,
                    )
                    practice_note = review_outcome.feedback
                    sentence_id_for_log = active_review_sentence.id
                    topic_for_log = active_review_sentence.topic
                    attempt_for_log = review_outcome.attempt_today
                    source_for_log = "review"
                    if review_outcome.outcome in ("advanced", "completed", "stepped_back"):
                        practice_service._active_review_by_session.pop(session_id, None)
                elif (
                    practice_service is not None
                    and session_id is not None
                    and active_sentence is not None
                    and is_attempt_on_sentence(active_sentence.text, report.words)
                ):
                    outcome, practice_note = practice_service.evaluate_attempt(
                        session_id=session_id,
                        sentence=active_sentence,
                        report=report,
                    )
                    sentence_id_for_log = active_sentence.id
                    topic_for_log = active_sentence.topic
                    attempt_for_log = outcome.attempt_number
                    source_for_log = "practice"
                    if outcome.status == "passed":
                        practice_passed = True
                        keep_practising = outcome.keep_practising or None
                event_logger.log_word_performance(
                    WordPerformanceEvent(
                        session_id=session_id,
                        sentence=report.sentence,
                        # Keyed by position too, so a repeated word keeps both scores.
                        word_scores={
                            f"{position}:{score.word}": score.error
                            for position, score in enumerate(report.words, start=1)
                            if score.error is not None
                        },
                        audio_path=audio_path,
                        sentence_id=sentence_id_for_log,
                        topic=topic_for_log,
                        attempt=attempt_for_log,
                        source=source_for_log,
                    )
                )

            scored_payload: dict[str, object] = {
                "type": "scored",
                "pronunciation_status": report.status,
                "words": [score.model_dump() for score in report.words],
            }
            if practice_passed is not None:
                scored_payload["practice_passed"] = practice_passed
            if keep_practising is not None:
                scored_payload["keep_practising"] = keep_practising
            yield ("scored", scored_payload)

            voice_prompt = (
                f"{load_prompt('voice_turn', level='B2 First')}\n\n"
                f"{format_report(report, practice_note=practice_note)}"
                f"{format_selector_hint(selected_topic, request.difficulty)}"
            )
            audio_message = build_audio_human_message(trimmed_wav, prompt_text=voice_prompt)
            event_logger.log_user_action(
                UserActionEvent(
                    action="voice_message_sent",
                    session_id=session_id,
                    metadata={"audio_path": audio_path},
                )
            )

            reply_text, examples = run_tutor_turn(
                [*to_langchain_messages(request.messages), audio_message],
                get_graph=get_graph,
                event_logger=event_logger,
                model_name=model_name,
                logged_messages=[
                    *[item.model_dump() for item in request.messages],
                    {"role": "user", "content": VOICE_MESSAGE_TEXT, "audio_path": audio_path},
                ],
                session_id=session_id,
                topic=selected_topic,
                difficulty=request.difficulty,
            )
            examples = use_spoken_examples(examples, report.words)
            if examples:
                active_pronunciation_cache.preload(examples)
            transcript, reply_text = split_transcript(reply_text)

            if session_id is not None:
                user_text = f"🎤 {transcript}" if transcript else VOICE_MESSAGE_TEXT
                session_store.append_message(
                    session_id,
                    "user",
                    user_text,
                    audio_path=audio_path,
                    words=report.words or None,
                    practice_passed=practice_passed,
                    keep_practising=keep_practising,
                )
                if reply_text:
                    session_store.append_message(
                        session_id, "assistant", reply_text, examples=examples
                    )

            yield (
                "reply",
                VoiceChatResponse(
                    reply=reply_text,
                    transcript=transcript,
                    audio_path=audio_path,
                    model=model_name,
                    pronunciation_status=report.status,
                    words=report.words,
                    examples=examples,
                    practice_passed=practice_passed,
                    keep_practising=keep_practising,
                ),
            )

        if request.stream:

            def event_stream() -> Iterator[str]:
                try:
                    for kind, payload in run_steps():
                        if kind == "reply":
                            assert isinstance(payload, VoiceChatResponse)
                            yield (
                                json.dumps(
                                    {"type": "reply", **payload.model_dump()},
                                    ensure_ascii=False,
                                )
                                + "\n"
                            )
                        else:
                            yield json.dumps(payload, ensure_ascii=False) + "\n"
                except HTTPException as exc:
                    yield (
                        json.dumps(
                            {
                                "type": "error",
                                "status": exc.status_code,
                                "detail": exc.detail,
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )

            return StreamingResponse(event_stream(), media_type="application/x-ndjson")

        final_response: VoiceChatResponse | None = None
        for kind, payload in run_steps():
            if kind == "reply":
                assert isinstance(payload, VoiceChatResponse)
                final_response = payload
        assert final_response is not None
        return final_response

    return router
