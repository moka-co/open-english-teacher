"""OpenRouter LLM client configuration."""

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_OPENROUTER_MODEL = "google/gemini-3.8-flash"
DEFAULT_REASONING_EFFORT = "low"
DEFAULT_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


class OpenRouterConfigError(ValueError):
    """Raised when required OpenRouter configuration is missing or invalid."""


def get_openrouter_api_key(api_key: str | None = None) -> str:
    """Return a validated OpenRouter API key from argument, environment, or .env."""
    if api_key is None:
        load_dotenv(dotenv_path=DEFAULT_ENV_PATH)
        raw_key = os.getenv("OPENROUTER_API_KEY", "")
    else:
        raw_key = api_key

    resolved_key = raw_key.strip()
    if not resolved_key:
        raise OpenRouterConfigError(
            "Missing OPENROUTER_API_KEY. Set OPENROUTER_API_KEY in your .env file "
            "(see .env.example)."
        )
    return resolved_key


def create_openrouter_chat_model(
    *,
    api_key: str | None = None,
    model: str = DEFAULT_OPENROUTER_MODEL,
    base_url: str = OPENROUTER_BASE_URL,
    temperature: float = 0.2,
) -> ChatOpenAI:
    """Create a ChatOpenAI client configured for OpenRouter."""
    resolved_key = get_openrouter_api_key(api_key)
    return ChatOpenAI(
        model=model,
        api_key=resolved_key,
        base_url=base_url,
        temperature=temperature,
        extra_body={"reasoning": {"effort": DEFAULT_REASONING_EFFORT}},
        default_headers={"X-Title": "Open English Teacher"},
    )
