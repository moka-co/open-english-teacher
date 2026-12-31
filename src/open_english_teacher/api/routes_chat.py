"""Tutor chat endpoints with structured action, agent-call, and session logging."""

from collections.abc import Callable

from fastapi import APIRouter
from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph

from open_english_teacher.api.errors import (
    format_selector_hint,
    resolve_selected_topic,
    run_tutor_turn,
    to_langchain_messages,
)
from open_english_teacher.api.schemas import (
    ChatRequest,
    ChatResponse,
    CurrentPracticeResponse,
    CurrentSentenceItem,
    PracticeOptionsResponse,
)
from open_english_teacher.config import DEFAULT_SETTINGS, Settings
from open_english_teacher.logging import EventLogger, UserActionEvent
from open_english_teacher.practice import PracticeService
from open_english_teacher.sessions import SessionStore
from open_english_teacher.voice.tts import PronunciationAudioCache

OPENING_INSTRUCTION = (
    "Start a new English practice session: greet me briefly and ask if "
    "I would like to try a phrase to say out loud."
)


def create_chat_router(
    *,
    get_graph: Callable[[], CompiledStateGraph],
    model_name: str,
    event_logger: EventLogger,
    session_store: SessionStore,
    practice_service: PracticeService,
    settings: Settings = DEFAULT_SETTINGS,
    pronunciation_cache: PronunciationAudioCache | None = None,
) -> APIRouter:
    """Create the router for tutor chat and session-start endpoints."""
    router = APIRouter()

    @router.get("/api/practice/options")
    def practice_options() -> PracticeOptionsResponse:
        """Return available B2 First themes and difficulty levels."""
        return PracticeOptionsResponse(
            themes=list(settings.load_themes()),
            difficulties=["easy", "medium", "hard"],
        )

    @router.get("/api/practice/current")
    def current_practice(session_id: int) -> CurrentPracticeResponse:
        """Return the sentence waiting to be read aloud in a chat, and which try comes next."""
        current = practice_service.get_current_practice(session_id)
        if current is None:
            return CurrentPracticeResponse()
        sentence = current.sentence
        return CurrentPracticeResponse(
            sentence=CurrentSentenceItem(
                id=sentence.id,
                topic=sentence.topic,
                text=sentence.text,
                difficulty=sentence.difficulty,
                is_review=current.is_review,
                attempt=current.attempt,
                max_attempts=current.max_attempts,
            )
        )

    @router.post("/api/session/start", response_model_exclude_none=True)
    def start_session() -> ChatResponse:
        """Start a practice session with an opening prompt from the tutor."""
        event_logger.log_user_action(UserActionEvent(action="session_start_requested"))
        reply_text, examples = run_tutor_turn(
            [HumanMessage(content=OPENING_INSTRUCTION)],
            get_graph=get_graph,
            event_logger=event_logger,
            model_name=model_name,
            logged_messages=[{"role": "user", "content": OPENING_INSTRUCTION}],
        )
        if pronunciation_cache is not None and examples:
            pronunciation_cache.preload(examples)
        return ChatResponse(reply=reply_text, model=model_name, examples=examples)

    @router.post("/api/chat", response_model_exclude_none=True)
    def chat(request: ChatRequest) -> ChatResponse:
        """Run a conversation turn through the LangGraph tutor."""
        session_id = request.session_id
        selected_topic = resolve_selected_topic(request.topic, settings)
        event_logger.log_user_action(
            UserActionEvent(
                action="chat_message_sent",
                session_id=session_id,
                metadata={"message_count": len(request.messages)},
            )
        )
        lc_messages = to_langchain_messages(request.messages)
        if (selected_topic is not None or request.difficulty is not None) and isinstance(
            lc_messages[-1], HumanMessage
        ):
            hint = format_selector_hint(selected_topic, request.difficulty)
            lc_messages[-1] = HumanMessage(content=f"{lc_messages[-1].content}{hint}")
        reply_text, examples = run_tutor_turn(
            lc_messages,
            get_graph=get_graph,
            event_logger=event_logger,
            model_name=model_name,
            logged_messages=[item.model_dump() for item in request.messages],
            session_id=session_id,
            topic=selected_topic,
            difficulty=request.difficulty,
            focus_words=request.focus_words,
        )
        if pronunciation_cache is not None and examples:
            pronunciation_cache.preload(examples)

        if session_id is not None:
            latest_user = request.messages[-1]
            if latest_user.role == "user":
                session_store.append_message(session_id, "user", latest_user.content)
            if reply_text:
                session_store.append_message(session_id, "assistant", reply_text, examples=examples)

        return ChatResponse(
            reply=reply_text, model=model_name, session_id=session_id, examples=examples
        )

    return router
