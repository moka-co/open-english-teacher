from __future__ import annotations

import pytest

from open_english_teacher.config import (
    ITALIAN_SPEAKER_ERRORS,
    Settings,
    format_native_language_guidance,
    get_reset_pin,
)
from open_english_teacher.users import (
    AuthSessionManager,
    UserRecord,
    UserStore,
    hash_pin,
    validate_pin,
    verify_pin,
)


def test_format_native_language_guidance_italian_returns_markdown() -> None:
    # Arrange
    lang = "italian"

    # Act
    guidance = format_native_language_guidance(lang)

    # Assert
    assert len(ITALIAN_SPEAKER_ERRORS) >= 7
    assert "Pronunciation check" in guidance
    assert "/ɪ/" in guidance or "ship" in guidance


def test_format_native_language_guidance_generic_or_unspecified_returns_empty() -> None:
    # Arrange / Act / Assert
    assert format_native_language_guidance("generic") == ""
    assert format_native_language_guidance("unspecified") == ""


def test_get_reset_pin_reads_settings_or_env(monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    monkeypatch.setenv("RESET_PIN", "  9876  ")
    default_settings = Settings()
    override_settings = Settings(reset_pin="  4321  ")

    # Act
    from_env = get_reset_pin(default_settings)
    from_override = get_reset_pin(override_settings)

    # Assert
    assert from_env == "9876"
    assert from_override == "4321"


def test_validate_pin_strips_and_enforces_length() -> None:
    # Arrange / Act / Assert
    assert validate_pin("  1234  ") == "1234"
    with pytest.raises(ValueError):
        validate_pin("123")
    with pytest.raises(ValueError):
        validate_pin("x" * 65)


def test_hash_and_verify_pin_round_trip() -> None:
    # Arrange
    pin = "5678"

    # Act
    hashed = hash_pin(pin)

    # Assert
    assert hashed.startswith("pbkdf2_sha256$200000$")
    assert verify_pin("5678", hashed) is True
    assert verify_pin("0000", hashed) is False
    assert verify_pin("5678", "") is False
    assert verify_pin("5678", "malformed") is False


def test_user_store_setup_unlock_reset_and_preferences(tmp_path) -> None:
    # Arrange
    store = UserStore(data_dir=tmp_path)

    # Act: initial user is unregistered
    initial = store.get_or_create_user()
    assert isinstance(initial, UserRecord)
    assert initial.is_registered is False
    assert initial.keep_data_enabled is True

    # Act: setup user
    registered = store.setup_user(pin="1234", native_language="italian", keep_data=False)
    assert registered.is_registered is True
    assert registered.native_language == "italian"
    assert registered.keep_data_enabled is False

    # Assert: cannot setup twice
    with pytest.raises(ValueError):
        store.setup_user(pin="9999", native_language="generic", keep_data=True)

    # Act: unlock with correct PIN
    assert store.unlock_or_reset_with_pin(pin="1234", configured_reset_pin="9999") == (True, False)
    assert store.unlock_or_reset_with_pin(pin="0000", configured_reset_pin="9999") == (False, False)

    # Act: unlock using RESET_PIN resets the PIN
    assert store.unlock_or_reset_with_pin(pin="9999", configured_reset_pin="9999") == (True, True)
    assert store.unlock_or_reset_with_pin(pin="9999", configured_reset_pin=None) == (True, False)

    # Act: reset_user_pin
    updated = store.reset_user_pin(
        provided_reset_pin="9999",
        configured_reset_pin="9999",
        new_pin="4321",
    )
    assert updated.is_registered is True
    assert store.unlock_or_reset_with_pin(pin="4321", configured_reset_pin=None) == (True, False)

    # Act: update_preferences
    prefs = store.update_preferences(keep_data=True, native_language="generic")
    assert prefs.keep_data_enabled is True
    assert prefs.native_language == "generic"


def test_auth_session_manager_lifecycle() -> None:
    # Arrange
    manager = AuthSessionManager()

    # Act
    token = manager.create_token()

    # Assert
    assert manager.is_valid(token) is True
    assert manager.is_valid(None) is False
    assert manager.is_valid("wrong") is False

    # Act: revoke
    manager.revoke(token)

    # Assert
    assert manager.is_valid(token) is False
