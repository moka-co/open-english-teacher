"""FastAPI application entrypoint."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from langgraph.graph.state import CompiledStateGraph

from open_english_teacher.agent import build_tutor_graph
from open_english_teacher.api import (
    create_chat_router,
    create_events_router,
    create_sessions_router,
    create_status_router,
    create_voice_router,
)
from open_english_teacher.llm import DEFAULT_OPENROUTER_MODEL
from open_english_teacher.logging import EventLogger
from open_english_teacher.pronunciation import PronunciationChecker, build_default_checker
from open_english_teacher.sessions import SessionStore
from open_english_teacher.voice.transcription import SpokenTranscriber, WhisperSpokenTranscriber
from open_english_teacher.voice.tts import EdgeTtsSynthesizer, SpeechSynthesizer


def create_app(
    *,
    tutor_graph: CompiledStateGraph | None = None,
    model_name: str = DEFAULT_OPENROUTER_MODEL,
    data_dir: Path | str = Path("data"),
    pronunciation_checker: PronunciationChecker | None = None,
    spoken_transcriber: SpokenTranscriber | None = None,
    speech_synthesizer: SpeechSynthesizer | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    application = FastAPI(title="Open English Teacher", version="0.1.0")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    cached_graph: CompiledStateGraph | None = tutor_graph
    event_logger = EventLogger(data_dir=data_dir)
    session_store = SessionStore(data_dir=data_dir)

    def get_graph() -> CompiledStateGraph:
        nonlocal cached_graph
        if cached_graph is None:
            cached_graph = build_tutor_graph()
        return cached_graph

    application.include_router(create_status_router(model_name=model_name))
    application.include_router(
        create_chat_router(
            get_graph=get_graph,
            model_name=model_name,
            event_logger=event_logger,
            session_store=session_store,
        )
    )
    application.include_router(create_events_router(event_logger=event_logger))
    application.include_router(
        create_sessions_router(
            session_store=session_store,
            event_logger=event_logger,
        )
    )
    application.include_router(
        create_voice_router(
            get_graph=get_graph,
            model_name=model_name,
            data_dir=data_dir,
            event_logger=event_logger,
            session_store=session_store,
            pronunciation_checker=pronunciation_checker,
            spoken_transcriber=spoken_transcriber,
            speech_synthesizer=speech_synthesizer,
        )
    )
    return application


app = create_app(
    pronunciation_checker=build_default_checker(),
    spoken_transcriber=WhisperSpokenTranscriber(),
    speech_synthesizer=EdgeTtsSynthesizer(),
)
