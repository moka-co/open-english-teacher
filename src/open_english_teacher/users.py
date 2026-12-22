from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from open_english_teacher.config import NativeLanguage
from open_english_teacher.db import init_db

_PBKDF2_ITERATIONS = 200_000
_HASH_PREFIX = "pbkdf2_sha256"


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def validate_pin(pin: str) -> str:
    """Strip whitespace and enforce PIN length between 4 and 64 characters."""
    cleaned = pin.strip()
    if len(cleaned) < 4 or len(cleaned) > 64:
        raise ValueError("PIN must be between 4 and 64 characters.")
    return cleaned


def hash_pin(pin: str) -> str:
    """Hash a validated PIN using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    cleaned = validate_pin(pin)
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        cleaned.encode("utf-8"),
        salt.encode("utf-8"),
        _PBKDF2_ITERATIONS,
    ).hex()
    return f"{_HASH_PREFIX}${_PBKDF2_ITERATIONS}${salt}${digest}"


def verify_pin(pin: str, pin_hash: str) -> bool:
    """Verify a candidate PIN against a stored PBKDF2-HMAC-SHA256 hash."""
    if not pin_hash:
        return False
    parts = pin_hash.split("$")
    if len(parts) != 4:
        return False
    prefix, iterations_str, salt, expected_hex = parts
    if prefix != _HASH_PREFIX:
        return False
    try:
        iterations = int(iterations_str)
    except ValueError:
        return False
    if iterations <= 0 or not salt or not expected_hex:
        return False

    candidate_hex = hashlib.pbkdf2_hmac(
        "sha256",
        pin.strip().encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()
    return hmac.compare_digest(candidate_hex, expected_hex)


class UserRecord(BaseModel):
    """Pydantic representation of a row in the SQLite `users` table."""

    id: int
    pin_hash: str
    native_language: NativeLanguage
    plan_path: str | None = None
    keep_data: int
    created_at: str

    @property
    def is_registered(self) -> bool:
        return bool(self.pin_hash)

    @property
    def keep_data_enabled(self) -> bool:
        return self.keep_data == 1


class UserStore:
    """Single-user persistence for PIN authentication and user preferences."""

    def __init__(self, data_dir: Path | str = Path("data")) -> None:
        self.data_dir = Path(data_dir)
        self.db_path = self.data_dir / "app.db"
        init_db(self.db_path)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> UserRecord:
        return UserRecord(
            id=int(row["id"]),
            pin_hash=str(row["pin_hash"]),
            native_language=row["native_language"],
            plan_path=row["plan_path"],
            keep_data=int(row["keep_data"]),
            created_at=str(row["created_at"]),
        )

    def get_or_create_user(self) -> UserRecord:
        """Fetch the single user row, or create an unregistered default row."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM users ORDER BY id ASC LIMIT 1").fetchone()
            if row is not None:
                return self._row_to_record(row)
            now = _utc_now_iso()
            cursor = conn.execute(
                """
                INSERT INTO users (pin_hash, native_language, plan_path, keep_data, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                ("", "unspecified", "plans/b2_themes.json", 1, now),
            )
            user_id = int(cursor.lastrowid)
            created = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return self._row_to_record(created)

    def setup_user(
        self,
        *,
        pin: str,
        native_language: Literal["italian", "generic"],
        keep_data: bool,
        plan_path: str = "plans/b2_themes.json",
    ) -> UserRecord:
        """Register the single user with a hashed PIN and initial preferences."""
        user = self.get_or_create_user()
        if user.is_registered:
            raise ValueError("User is already registered.")
        pin_hash = hash_pin(pin)
        keep_int = 1 if keep_data else 0
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE users
                SET pin_hash = ?, native_language = ?, plan_path = ?, keep_data = ?
                WHERE id = ?
                """,
                (pin_hash, native_language, plan_path, keep_int, user.id),
            )
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user.id,)).fetchone()
            return self._row_to_record(row)

    def unlock_or_reset_with_pin(
        self,
        *,
        pin: str,
        configured_reset_pin: str | None,
    ) -> tuple[bool, bool]:
        """Verify PIN, or reset PIN if it matches configured RESET_PIN."""
        user = self.get_or_create_user()
        if not user.is_registered:
            return (False, False)
        if verify_pin(pin, user.pin_hash):
            return (True, False)
        cleaned = pin.strip()
        if (
            configured_reset_pin
            and len(cleaned) >= 4
            and hmac.compare_digest(cleaned, configured_reset_pin)
        ):
            new_hash = hash_pin(cleaned)
            with self._connect() as conn:
                conn.execute(
                    "UPDATE users SET pin_hash = ? WHERE id = ?",
                    (new_hash, user.id),
                )
            return (True, True)
        return (False, False)

    def reset_user_pin(
        self,
        *,
        provided_reset_pin: str,
        configured_reset_pin: str | None,
        new_pin: str,
    ) -> UserRecord:
        """Reset the user's PIN using the configured RESET_PIN without losing data."""
        if not configured_reset_pin:
            raise ValueError("RESET_PIN is not configured.")
        if not hmac.compare_digest(provided_reset_pin.strip(), configured_reset_pin):
            raise ValueError("Invalid RESET_PIN.")
        user = self.get_or_create_user()
        new_hash = hash_pin(new_pin)
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET pin_hash = ? WHERE id = ?",
                (new_hash, user.id),
            )
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user.id,)).fetchone()
            return self._row_to_record(row)

    def update_preferences(
        self,
        *,
        keep_data: bool | None = None,
        native_language: NativeLanguage | None = None,
    ) -> UserRecord:
        """Update keep_data and/or native_language on the single user row."""
        user = self.get_or_create_user()
        new_keep = (1 if keep_data else 0) if keep_data is not None else user.keep_data
        new_lang = native_language if native_language is not None else user.native_language
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET keep_data = ?, native_language = ? WHERE id = ?",
                (new_keep, new_lang, user.id),
            )
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user.id,)).fetchone()
            return self._row_to_record(row)


class AuthSessionManager:
    """In-memory session token store for unlocked browser sessions."""

    def __init__(self) -> None:
        self._tokens: set[str] = set()

    def create_token(self) -> str:
        token = secrets.token_urlsafe(32)
        self._tokens.add(token)
        return token

    def is_valid(self, token: str | None) -> bool:
        if not token:
            return False
        return token in self._tokens

    def revoke(self, token: str | None) -> None:
        if token:
            self._tokens.discard(token)
