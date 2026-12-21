"""Tutor chat endpoints with structured action and agent-call logging."""

from collections.abc import Callable
from time import perf_counter

from fastapi import APIRouter
from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph

from open_english_teacher.api.errors import (
    extract_reasoning_text,
    extract_reply_text,
    raise_chat_http_error,
    to_langchain_messages,
)
from open_english_teacher.api.schemas import ChatRequest, ChatResponse
from open_english_teacher.logging import AgentCallEvent, EventLogger, UserActionEvent


def create_chat_router(
    *,
    get_graph: Callable[[], CompiledStateGraph],
    model_name: str,
    event_logger: EventLogger,
) -> APIRouter:
    """Create the router for tutor chat and session-start endpoints."""
    router = APIRouter()

    @router.post("/api/session/start", response_model=ChatResponse)
    def start_session() -> ChatResponse:
        """Start a practice session with an opening prompt from the tutor."""
        opening_instruction = (
            "Start a new English practice session: greet me briefly and ask if "
            "I would like to try a phrase to say out loud."
        )
        event_logger.log_user_action(UserActionEvent(action="session_start_requested"))

        start = perf_counter()
        try:
            graph = get_graph()
            result = graph.invoke({"messages": [HumanMessage(content=opening_instruction)]})
        except Exception as exc:
            raise_chat_http_error(exc)

        elapsed_ms = round((perf_counter() - start) * 1000.0, 2)
        messages = result.get("messages", [])
        last_message = messages[-1] if messages else None
        reply_text = extract_reply_text(last_message.content) if last_message else ""
        event_logger.log_agent_call(
            AgentCallEvent(
                model=model_name,
                input_messages=[{"role": "user", "content": opening_instruction}],
                reply=reply_text,
                cot=extract_reasoning_text(last_message),
                duration_ms=elapsed_ms,
            )
        )
        return ChatResponse(reply=reply_text, model=model_name)

    @router.post("/api/chat", response_model=ChatResponse)
    def chat(request: ChatRequest) -> ChatResponse:
        """Run a conversation turn through the LangGraph tutor."""
        event_logger.log_user_action(
            UserActionEvent(
                action="chat_message_sent",
                metadata={"message_count": len(request.messages)},
            )
        )

        start = perf_counter()
        try:
            graph = get_graph()
            result = graph.invoke({"messages": to_langchain_messages(request.messages)})
        except Exception as exc:
            raise_chat_http_error(exc)

        elapsed_ms = round((perf_counter() - start) * 1000.0, 2)
        messages = result.get("messages", [])
        last_message = messages[-1] if messages else None
        reply_text = extract_reply_text(last_message.content) if last_message else ""
        event_logger.log_agent_call(
            AgentCallEvent(
                model=model_name,
                input_messages=[item.model_dump() for item in request.messages],
                reply=reply_text,
                cot=extract_reasoning_text(last_message),
                duration_ms=elapsed_ms,
            )
        )
        return ChatResponse(reply=reply_text, model=model_name)

    return router
