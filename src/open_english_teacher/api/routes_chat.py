"""Tutor chat endpoints with structured action, agent-call, and session logging."""

from collections.abc import Callable

from fastapi import APIRouter
from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph

from open_english_teacher.api.errors import run_tutor_turn, to_langchain_messages
from open_english_teacher.api.schemas import ChatRequest, ChatResponse
from open_english_teacher.logging import EventLogger, UserActionEvent
from open_english_teacher.sessions import SessionStore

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
) -> APIRouter:
    """Create the router for tutor chat and session-start endpoints."""
    router = APIRouter()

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
        return ChatResponse(reply=reply_text, model=model_name, examples=examples)

    @router.post("/api/chat", response_model_exclude_none=True)
    def chat(request: ChatRequest) -> ChatResponse:
        """Run a conversation turn through the LangGraph tutor."""
        session_id = request.session_id
        event_logger.log_user_action(
            UserActionEvent(
                action="chat_message_sent",
                session_id=session_id,
                metadata={"message_count": len(request.messages)},
            )
        )
        reply_text, examples = run_tutor_turn(
            to_langchain_messages(request.messages),
            get_graph=get_graph,
            event_logger=event_logger,
            model_name=model_name,
            logged_messages=[item.model_dump() for item in request.messages],
            session_id=session_id,
        )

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
