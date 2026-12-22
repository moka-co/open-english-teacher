"""FastAPI application entrypoint."""

from functools import cache
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph.state import CompiledStateGraph

from open_english_teacher.agent import build_tutor_graph, create_generate_exercise_phrase_tool
from open_english_teacher.api.routes_chat import create_chat_router
from open_english_teacher.api.routes_events import create_events_router
from open_english_teacher.api.routes_review import create_review_router
from open_english_teacher.api.routes_sessions import create_sessions_router
from open_english_teacher.api.routes_statistics import create_statistics_router
from open_english_teacher.api.routes_status import create_status_router
from open_english_teacher.api.routes_voice import create_voice_router
from open_english_teacher.config import DEFAULT_SETTINGS, Settings
from open_english_teacher.llm import DEFAULT_OPENROUTER_MODEL
from open_english_teacher.logging import EventLogger
from open_english_teacher.practice import (
    LLMSentenceGenerator,
    PracticeService,
    SentenceGenerator,
    SentenceStore,
)
from open_english_teacher.pronunciation import PronunciationChecker, build_default_checker
from open_english_teacher.sessions import SessionStore
from open_english_teacher.voice.transcription import SpokenTranscriber, WhisperSpokenTranscriber
from open_english_teacher.voice.tts import EdgeTtsSynthesizer, SpeechSynthesizer
from open_english_teacher.words import WordStore


def create_app(
    *,
    tutor_graph: CompiledStateGraph | None = None,
    tutor_model: BaseChatModel | None = None,
    sentence_generator: SentenceGenerator | None = None,
    settings: Settings = DEFAULT_SETTINGS,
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

    event_logger = EventLogger(data_dir=data_dir)
    session_store = SessionStore(data_dir=data_dir)
    sentence_store = SentenceStore(data_dir=data_dir)
    word_store = WordStore(data_dir=data_dir)
    practice_service = PracticeService(
        sentence_store=sentence_store,
        session_store=session_store,
        generator=sentence_generator or LLMSentenceGenerator(),
        settings=settings,
    )
    practice_tool = create_generate_exercise_phrase_tool(practice_service)

    @cache
    def get_graph() -> CompiledStateGraph:
        return (
            tutor_graph
            if tutor_graph is not None
            else build_tutor_graph(model=tutor_model, tools=[practice_tool])
        )

    application.include_router(create_status_router(model_name=model_name))
    application.include_router(
        create_chat_router(
            get_graph=get_graph,
            model_name=model_name,
            event_logger=event_logger,
            session_store=session_store,
            settings=settings,
        )
    )
    application.include_router(create_events_router(event_logger=event_logger))
    application.include_router(
        create_sessions_router(session_store=session_store, event_logger=event_logger)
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
            practice_service=practice_service,
            word_store=word_store,
            settings=settings,
        )
    )
    application.include_router(
        create_review_router(
            data_dir=data_dir,
            event_logger=event_logger,
            practice_service=practice_service,
            word_store=word_store,
            pronunciation_checker=pronunciation_checker,
        )
    )
    application.include_router(
        create_statistics_router(
            session_store=session_store,
            sentence_store=sentence_store,
            word_store=word_store,
            settings=settings,
        )
    )
    return application


app = create_app(
    pronunciation_checker=build_default_checker(),
    spoken_transcriber=WhisperSpokenTranscriber(),
    speech_synthesizer=EdgeTtsSynthesizer(),
)
