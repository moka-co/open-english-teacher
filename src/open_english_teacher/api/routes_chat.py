"""Text chat and session initialization routes."""

from collections.abc import Callable

from fastapi import APIRouter
from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph

from open_english_teacher.api.errors import (
    extract_reply_text,
    raise_chat_http_error,
    to_langchain_messages,
)
from open_english_teacher.api.schemas import ChatRequest, ChatResponse


def create_chat_router(
    get_graph: Callable[[], CompiledStateGraph],
    model_name: str,
) -> APIRouter:
    """Create the router for text chat and session start endpoints."""
    router = APIRouter()

    @router.post("/api/session/start", response_model=ChatResponse)
    def start_session() -> ChatResponse:
        """Start a practice session with an opening prompt from the tutor."""
        opening_instruction = (
            "Start a new English practice session: greet me briefly and ask if "
            "I would like to try a phrase to say out loud."
        )
        try:
            graph = get_graph()
            result = graph.invoke({"messages": [HumanMessage(content=opening_instruction)]})
        except Exception as exc:
            raise_chat_http_error(exc)

        messages = result.get("messages", [])
        reply_text = extract_reply_text(messages[-1].content) if messages else ""
        return ChatResponse(reply=reply_text, model=model_name)

    @router.post("/api/chat", response_model=ChatResponse)
    def chat(request: ChatRequest) -> ChatResponse:
        """Run a conversation turn through the LangGraph tutor."""
        try:
            graph = get_graph()
            result = graph.invoke({"messages": to_langchain_messages(request.messages)})
        except Exception as exc:
            raise_chat_http_error(exc)

        messages = result.get("messages", [])
        reply_text = extract_reply_text(messages[-1].content) if messages else ""
        return ChatResponse(reply=reply_text, model=model_name)

    return router
