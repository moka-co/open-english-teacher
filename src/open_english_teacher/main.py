"""FastAPI application entrypoint."""

from typing import Annotated, Any, Literal

import openai
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel, Field, StringConstraints

from open_english_teacher.agent import build_tutor_graph
from open_english_teacher.llm import (
    DEFAULT_OPENROUTER_MODEL,
    OpenRouterConfigError,
    get_openrouter_api_key,
)


class ChatMessageInput(BaseModel):
    """Single chat message sent from the frontend."""

    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ChatRequest(BaseModel):
    """Request payload for the tutor chat endpoint."""

    messages: list[ChatMessageInput] = Field(min_length=1)


class ChatResponse(BaseModel):
    """Response payload returned by the tutor chat endpoint."""

    reply: str
    model: str


class StatusResponse(BaseModel):
    """Configuration readiness payload."""

    configured: bool
    model: str


def _extract_reply_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                text = block.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "".join(parts).strip()
    return str(content).strip()


def _to_langchain_messages(messages: list[ChatMessageInput]) -> list[AnyMessage]:
    converted: list[AnyMessage] = []
    for item in messages:
        if item.role == "user":
            converted.append(HumanMessage(content=item.content))
        else:
            converted.append(AIMessage(content=item.content))
    return converted


def _raise_chat_http_error(exc: Exception) -> None:
    if isinstance(exc, OpenRouterConfigError):
        raise HTTPException(
            status_code=503,
            detail={
                "message": str(exc),
                "tip": "Add OPENROUTER_API_KEY=... to your .env file and restart the backend.",
            },
        ) from exc
    if isinstance(exc, openai.AuthenticationError):
        raise HTTPException(
            status_code=401,
            detail={
                "message": "OpenRouter rejected the API key.",
                "tip": "Check that OPENROUTER_API_KEY in .env is valid on openrouter.ai.",
            },
        ) from exc
    if isinstance(exc, openai.RateLimitError):
        raise HTTPException(
            status_code=429,
            detail={
                "message": "OpenRouter rate limit or quota reached.",
                "tip": "Wait a moment or check your OpenRouter usage limits and credits.",
            },
        ) from exc
    if isinstance(exc, openai.APIStatusError):
        tip = (
            "Your OpenRouter account may need credits; check your balance on openrouter.ai."
            if exc.status_code == 402
            else "Check model availability and your OpenRouter request configuration, then retry."
        )
        raise HTTPException(
            status_code=502,
            detail={
                "message": f"OpenRouter returned status {exc.status_code}.",
                "tip": tip,
            },
        ) from exc
    raise HTTPException(
        status_code=502,
        detail={
            "message": f"Failed to reach OpenRouter: {exc}",
            "tip": "Check your internet connection and OpenRouter status, then try again.",
        },
    ) from exc


def create_app(
    *,
    tutor_graph: CompiledStateGraph | None = None,
    model_name: str = DEFAULT_OPENROUTER_MODEL,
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

    def get_graph() -> CompiledStateGraph:
        nonlocal cached_graph
        if cached_graph is None:
            cached_graph = build_tutor_graph()
        return cached_graph

    @application.get("/health")
    def health() -> dict[str, str]:
        """Return service health status."""
        return {"status": "ok"}

    @application.get("/api/status", response_model=StatusResponse)
    def status() -> StatusResponse:
        """Return whether OpenRouter API credentials are configured."""
        try:
            get_openrouter_api_key()
            configured = True
        except OpenRouterConfigError:
            configured = False
        return StatusResponse(configured=configured, model=model_name)

    @application.post("/api/session/start", response_model=ChatResponse)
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
            _raise_chat_http_error(exc)

        messages = result.get("messages", [])
        reply_text = _extract_reply_text(messages[-1].content) if messages else ""
        return ChatResponse(reply=reply_text, model=model_name)

    @application.post("/api/chat", response_model=ChatResponse)
    def chat(request: ChatRequest) -> ChatResponse:
        """Run a conversation turn through the LangGraph tutor."""
        try:
            graph = get_graph()
            result = graph.invoke({"messages": _to_langchain_messages(request.messages)})
        except Exception as exc:
            _raise_chat_http_error(exc)

        messages = result.get("messages", [])
        reply_text = _extract_reply_text(messages[-1].content) if messages else ""
        return ChatResponse(reply=reply_text, model=model_name)

    return application


app = create_app()
