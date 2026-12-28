"""Shared tutor invocation, message conversion and HTTP error mapping helpers."""

from collections.abc import Callable, Sequence
from time import perf_counter
from typing import Any

import openai
from fastapi import HTTPException
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph

from open_english_teacher.agent import bind_session_id
from open_english_teacher.api.schemas import ChatMessageInput
from open_english_teacher.config import Difficulty, Settings
from open_english_teacher.llm import OpenRouterConfigError
from open_english_teacher.logging import AgentCallEvent, EventLogger
from open_english_teacher.practice import resolve_topic
from open_english_teacher.voice.examples import split_examples


def extract_reasoning_text(message: AnyMessage) -> str | None:
    """Extract optional CoT/reasoning text from an AIMessage if present."""
    for source in (message.additional_kwargs, message.response_metadata):
        reasoning = source.get("reasoning") or source.get("reasoning_content")
        if isinstance(reasoning, str) and reasoning.strip():
            return reasoning.strip()
    return None


def to_langchain_messages(messages: list[ChatMessageInput]) -> list[AnyMessage]:
    """Convert API chat messages to LangChain message objects."""
    return [
        (HumanMessage if item.role == "user" else AIMessage)(content=item.content)
        for item in messages
    ]


def http_error(status_code: int, message: str, tip: str) -> HTTPException:
    """Build an HTTP error with the message and tip the frontend shows."""
    return HTTPException(status_code=status_code, detail={"message": message, "tip": tip})


def chat_http_error(exc: Exception) -> HTTPException:
    """Translate LLM/OpenRouter errors into structured FastAPI HTTP errors."""
    if isinstance(exc, OpenRouterConfigError):
        tip = "Add OPENROUTER_API_KEY=... to your .env file and restart the backend."
        return http_error(503, str(exc), tip)
    if isinstance(exc, openai.AuthenticationError):
        tip = "Check that OPENROUTER_API_KEY in .env is valid on openrouter.ai."
        return http_error(401, "OpenRouter rejected the API key.", tip)
    if isinstance(exc, openai.RateLimitError):
        tip = "Wait a moment or check your OpenRouter usage limits and credits."
        return http_error(429, "OpenRouter rate limit or quota reached.", tip)
    if isinstance(exc, openai.APIStatusError):
        tip = "Check model availability and your OpenRouter request configuration, then retry."
        if exc.status_code == 402:
            tip = "Your OpenRouter account may need credits; check your balance on openrouter.ai."
        return http_error(502, f"OpenRouter returned status {exc.status_code}.", tip)
    tip = "Check your internet connection and OpenRouter status, then try again."
    return http_error(502, f"Failed to reach OpenRouter: {exc}", tip)


def resolve_selected_topic(topic: str | None, settings: Settings) -> str | None:
    """Validate an optional user-selected B2 theme, raising HTTP 400 on unknown themes."""
    if topic is None:
        return None
    try:
        return resolve_topic(topic, settings.load_themes())
    except ValueError as exc:
        raise http_error(400, str(exc), "Choose one of the B2 First themes or Automatic.") from exc


def format_selector_hint(topic: str | None, difficulty: Difficulty | None) -> str:
    """Format an optional prompt hint for user-selected topic and difficulty."""
    parts: list[str] = []
    if topic is not None:
        parts.append(f"topic: {topic}")
    if difficulty is not None:
        parts.append(f"difficulty: {difficulty}")
    if not parts:
        return ""
    return f"\n\n[Selected exercise preferences — {', '.join(parts)}]"


def run_tutor_turn(
    messages: list[AnyMessage],
    *,
    get_graph: Callable[[], CompiledStateGraph],
    event_logger: EventLogger,
    model_name: str,
    logged_messages: list[dict[str, Any]],
    session_id: int | None = None,
    topic: str | None = None,
    difficulty: Difficulty | None = None,
    focus_words: Sequence[str] = (),
) -> tuple[str, list[str] | None]:
    """Ask the tutor, log the call, and return its reply and any pronunciation examples."""
    start = perf_counter()
    try:
        with bind_session_id(
            session_id, topic=topic, difficulty=difficulty, focus_words=focus_words
        ):
            reply = get_graph().invoke({"messages": messages})["messages"][-1]
    except Exception as exc:
        raise chat_http_error(exc) from exc

    elapsed_ms = round((perf_counter() - start) * 1000.0, 2)
    reply_text = reply.text.strip()
    event_logger.log_agent_call(
        AgentCallEvent(
            session_id=session_id,
            model=model_name,
            input_messages=logged_messages,
            reply=reply_text,
            cot=extract_reasoning_text(reply),
            duration_ms=elapsed_ms,
        )
    )
    reply_text, examples = split_examples(reply_text)
    return reply_text, examples or None
