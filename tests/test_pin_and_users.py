from __future__ import annotations

from pathlib import Path

import pytest

from open_english_teacher.config import (
    ITALIAN_SPEAKER_ERRORS,
    Settings,
    format_native_language_guidance,
    get_reset_pin,
)
from open_english_teacher.sessions import SessionStore
from open_english_teacher.users import (
    AuthSessionManager,
    UserRecord,
    UserStore,
    hash_pin,
    validate_pin,
    verify_pin,
)


def test_format_native_language_guidance_when_italian_returns_markdown() -> None:
    # Arrange
    lang = "italian"

    # Act
    guidance = format_native_language_guidance(lang)

    # Assert
    assert len(ITALIAN_SPEAKER_ERRORS) >= 7
    assert "Pronunciation check" in guidance
    assert "/ɪ/" in guidance or "ship" in guidance


def test_format_native_language_guidance_when_generic_or_unspecified_returns_empty() -> None:
    # Arrange
    languages = ("generic", "unspecified")

    # Act
    results = [format_native_language_guidance(lang) for lang in languages]

    # Assert
    assert results == ["", ""]


def test_get_reset_pin_when_set_in_env_file_or_settings_returns_value(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Arrange
    monkeypatch.delenv("RESET_PIN", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("RESET_PIN=  7654  \n", encoding="utf-8")
    default_settings = Settings()
    override_settings = Settings(reset_pin="  4321  ")

    # Act
    from_env_file = get_reset_pin(default_settings, env_path=env_file)
    from_override = get_reset_pin(override_settings, env_path=env_file)

    # Assert
    assert from_env_file == "7654"
    assert from_override == "4321"


def test_validate_pin_when_valid_or_out_of_bounds_strips_or_raises() -> None:
    # Arrange
    valid_raw = "  1234  "
    short_raw = "123"
    long_raw = "x" * 65

    # Act
    cleaned = validate_pin(valid_raw)

    # Assert
    assert cleaned == "1234"
    with pytest.raises(ValueError):
        validate_pin(short_raw)
    with pytest.raises(ValueError):
        validate_pin(long_raw)


def test_hash_and_verify_pin_when_checked_matches_only_original() -> None:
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


def test_user_store_when_setup_unlock_reset_and_preferences_persists_state(
    tmp_path: Path,
) -> None:
    # Arrange
    store = UserStore(data_dir=tmp_path)

    # Act
    initial = store.get_or_create_user()
    registered = store.setup_user(pin="1234", native_language="italian", keep_data=False)

    # Assert
    assert isinstance(initial, UserRecord)
    assert initial.is_registered is False
    assert initial.keep_data_enabled is True
    assert initial.created_at.endswith("Z")
    assert "." not in initial.created_at
    assert registered.is_registered is True
    assert registered.native_language == "italian"
    assert registered.keep_data_enabled is False
    with pytest.raises(ValueError):
        store.setup_user(pin="9999", native_language="generic", keep_data=True)

    # Act
    ok_unlock = store.unlock_or_reset_with_pin(pin="1234", configured_reset_pin="9999")
    bad_unlock = store.unlock_or_reset_with_pin(pin="0000", configured_reset_pin="9999")
    reset_unlock = store.unlock_or_reset_with_pin(pin="9999", configured_reset_pin="9999")
    after_reset = store.unlock_or_reset_with_pin(pin="9999", configured_reset_pin=None)
    updated = store.reset_user_pin(
        provided_reset_pin="9999",
        configured_reset_pin="9999",
        new_pin="4321",
    )
    new_pin_unlock = store.unlock_or_reset_with_pin(pin="4321", configured_reset_pin=None)
    prefs = store.update_preferences(keep_data=True, native_language="generic")

    # Assert
    assert ok_unlock == (True, False)
    assert bad_unlock == (False, False)
    assert reset_unlock == (True, True)
    assert after_reset == (True, False)
    assert updated.is_registered is True
    assert new_pin_unlock == (True, False)
    assert prefs.keep_data_enabled is True
    assert prefs.native_language == "generic"


def test_session_store_when_bootstrapping_user_sets_default_plan_path(tmp_path: Path) -> None:
    # Arrange
    SessionStore(data_dir=tmp_path)

    # Act
    user = UserStore(data_dir=tmp_path).get_or_create_user()

    # Assert
    assert user.plan_path == "plans/b2_themes.json"
    assert user.created_at.endswith("Z")


def test_auth_session_manager_when_created_and_revoked_tracks_validity() -> None:
    # Arrange
    manager = AuthSessionManager()

    # Act
    token = manager.create_token()

    # Assert
    assert manager.is_valid(token) is True
    assert manager.is_valid(None) is False
    assert manager.is_valid("wrong") is False

    # Act
    manager.revoke(token)

    # Assert
    assert manager.is_valid(token) is False
