"""Shared message conversion and HTTP error mapping helpers."""

from typing import Any, NoReturn

import openai
from fastapi import HTTPException
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage

from open_english_teacher.api.schemas import ChatMessageInput
from open_english_teacher.llm import OpenRouterConfigError


def extract_reply_text(content: Any) -> str:
    """Extract plain text from a LangChain AIMessage content payload."""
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


def extract_reasoning_text(message: Any) -> str | None:
    """Extract optional CoT/reasoning text from an AIMessage if present."""
    if not isinstance(message, AIMessage):
        return None
    for source in (message.additional_kwargs, message.response_metadata):
        if isinstance(source, dict):
            reasoning = source.get("reasoning") or source.get("reasoning_content")
            if isinstance(reasoning, str) and reasoning.strip():
                return reasoning.strip()
    return None


def to_langchain_messages(messages: list[ChatMessageInput]) -> list[AnyMessage]:
    """Convert API chat messages to LangChain message objects."""
    converted: list[AnyMessage] = []
    for item in messages:
        if item.role == "user":
            converted.append(HumanMessage(content=item.content))
        else:
            converted.append(AIMessage(content=item.content))
    return converted


def raise_chat_http_error(exc: Exception) -> NoReturn:
    """Translate LLM/OpenRouter errors into structured FastAPI HTTP errors."""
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
