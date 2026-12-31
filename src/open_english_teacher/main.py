"""FastAPI application entrypoint."""

from collections.abc import Callable
from contextlib import asynccontextmanager
from functools import cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph.state import CompiledStateGraph

from open_english_teacher.agent import build_tutor_graph, create_generate_exercise_phrase_tool
from open_english_teacher.api.routes_auth import (
    create_auth_router,
    extract_session_token,
)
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
from open_english_teacher.users import AuthSessionManager, UserStore
from open_english_teacher.voice.transcription import SpokenTranscriber, WhisperSpokenTranscriber
from open_english_teacher.voice.tts import (
    EdgeTtsSynthesizer,
    PronunciationAudioCache,
    SpeechSynthesizer,
)
from open_english_teacher.warmup import ModelWarmupTracker, configure_app_logging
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
    warmup_models: bool = False,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    configure_app_logging()
    warmup_tracker = ModelWarmupTracker()
    warmup_steps: list[tuple[str, Callable[[], Any]]] = []
    if warmup_models:
        if pronunciation_checker is not None:
            warmup_steps.append(("Loading phonetic model", pronunciation_checker.warmup))
        if spoken_transcriber is not None:
            warmup_fn = getattr(spoken_transcriber, "warmup", None)
            if callable(warmup_fn):
                warmup_steps.append(("Loading Whisper model", warmup_fn))

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if warmup_steps:
            warmup_tracker.start_in_background(warmup_steps)
        yield

    application = FastAPI(title="Open English Teacher", version="0.1.0", lifespan=lifespan)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    event_logger = EventLogger(data_dir=data_dir)
    user_store = UserStore(data_dir=data_dir)
    auth_manager = AuthSessionManager()
    session_store = SessionStore(data_dir=data_dir)
    sentence_store = SentenceStore(data_dir=data_dir)
    word_store = WordStore(data_dir=data_dir)

    def _native_language():
        return user_store.get_or_create_user().native_language

    pronunciation_cache = PronunciationAudioCache(data_dir=data_dir, synthesizer=speech_synthesizer)
    practice_service = PracticeService(
        sentence_store=sentence_store,
        session_store=session_store,
        generator=sentence_generator
        or LLMSentenceGenerator(native_language_provider=_native_language),
        settings=settings,
    )
    practice_tool = create_generate_exercise_phrase_tool(
        practice_service, pronunciation_cache=pronunciation_cache
    )

    @cache
    def get_graph() -> CompiledStateGraph:
        return (
            tutor_graph
            if tutor_graph is not None
            else build_tutor_graph(
                model=tutor_model,
                tools=[practice_tool],
                native_language_provider=_native_language,
            )
        )

    @application.middleware("http")
    async def require_pin_unlock(request: Request, call_next):
        path = request.url.path
        if (
            request.method != "OPTIONS"
            and path.startswith("/api/")
            and path not in ("/api/status", "/api/status/models")
            and not path.startswith("/api/auth/")
        ):
            user = user_store.get_or_create_user()
            if user.is_registered and not auth_manager.is_valid(extract_session_token(request)):
                return JSONResponse(
                    status_code=401,
                    content={
                        "detail": {
                            "message": "App is locked. Enter your PIN to continue.",
                            "tip": (
                                "Unlock with your PIN, or set RESET_PIN in .env "
                                "to reset a forgotten PIN."
                            ),
                        }
                    },
                )
        return await call_next(request)

    application.include_router(
        create_auth_router(
            user_store=user_store,
            auth_manager=auth_manager,
            session_store=session_store,
            settings=settings,
        )
    )
    application.include_router(
        create_status_router(model_name=model_name, warmup_tracker=warmup_tracker)
    )
    application.include_router(
        create_chat_router(
            get_graph=get_graph,
            model_name=model_name,
            event_logger=event_logger,
            session_store=session_store,
            practice_service=practice_service,
            settings=settings,
            pronunciation_cache=pronunciation_cache,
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
            pronunciation_cache=pronunciation_cache,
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
    warmup_models=True,
)
