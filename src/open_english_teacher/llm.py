"""OpenRouter LLM client configuration."""

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_OPENROUTER_MODEL = "google/gemini-3.8-flash"
DEFAULT_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


class OpenRouterConfigError(ValueError):
    """Raised when required OpenRouter configuration is missing or invalid."""


def get_openrouter_api_key(api_key: str | None = None) -> str:
    """Return a validated OpenRouter API key from argument, environment, or .env."""
    if api_key is None:
        load_dotenv(dotenv_path=DEFAULT_ENV_PATH)
        api_key = os.getenv("OPENROUTER_API_KEY", "")
    api_key = api_key.strip()
    if not api_key:
        raise OpenRouterConfigError(
            "Missing OPENROUTER_API_KEY. Set OPENROUTER_API_KEY in your .env file "
            "(see .env.example)."
        )
    return api_key


def create_openrouter_chat_model(
    *, api_key: str | None = None, temperature: float = 0.2
) -> ChatOpenAI:
    """Create a ChatOpenAI client configured for OpenRouter."""
    return ChatOpenAI(
        model=DEFAULT_OPENROUTER_MODEL,
        api_key=get_openrouter_api_key(api_key),
        base_url=OPENROUTER_BASE_URL,
        temperature=temperature,
        extra_body={"reasoning": {"effort": "low"}},
        default_headers={"X-Title": "Open English Teacher"},
    )
