import pytest

from open_english_teacher.llm import (
    DEFAULT_OPENROUTER_MODEL,
    OPENROUTER_BASE_URL,
    OpenRouterConfigError,
    create_openrouter_chat_model,
)


def test_create_openrouter_chat_model_when_api_key_missing_raises_config_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    monkeypatch.setattr("open_english_teacher.llm.load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    # Act & Assert
    with pytest.raises(OpenRouterConfigError) as exc_info:
        create_openrouter_chat_model()

    assert "OPENROUTER_API_KEY" in str(exc_info.value)
    assert ".env" in str(exc_info.value)


def test_create_openrouter_chat_model_when_api_key_whitespace_raises_config_error() -> None:
    # Arrange
    api_key = "   "

    # Act & Assert
    with pytest.raises(OpenRouterConfigError):
        create_openrouter_chat_model(api_key=api_key)


def test_create_openrouter_chat_model_when_api_key_provided_configures_openrouter_client() -> None:
    # Arrange
    api_key = "sk-or-test-key"

    # Act
    model = create_openrouter_chat_model(api_key=api_key)

    # Assert
    assert model.model_name == DEFAULT_OPENROUTER_MODEL
    assert DEFAULT_OPENROUTER_MODEL == "google/gemini-3.8-flash"
    assert model.openai_api_base == OPENROUTER_BASE_URL
    assert OPENROUTER_BASE_URL == "https://openrouter.ai/api/v1"


def test_create_openrouter_chat_model_when_created_requests_low_reasoning_effort() -> None:
    # Arrange
    api_key = "sk-or-test-key"

    # Act
    model = create_openrouter_chat_model(api_key=api_key)

    # Assert
    assert model.extra_body == {"reasoning": {"effort": "low"}}
