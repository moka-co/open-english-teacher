"""PIN authentication, first-time setup, user settings, and data-deletion endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response

from open_english_teacher.api.errors import http_error
from open_english_teacher.api.schemas import (
    AuthResetPinRequest,
    AuthSetupRequest,
    AuthStatusResponse,
    AuthUnlockRequest,
    AuthUnlockResponse,
    UserSettingsResponse,
    UserSettingsUpdateRequest,
)
from open_english_teacher.config import DEFAULT_SETTINGS, Settings, get_reset_pin
from open_english_teacher.sessions import ActiveSessionPayload, SessionStore
from open_english_teacher.users import AuthSessionManager, UserRecord, UserStore

SESSION_COOKIE_NAME = "oet_session"


def extract_session_token(request: Request) -> str | None:
    """Extract the session token from the oet_session cookie or Authorization Bearer header."""
    if cookie_token := request.cookies.get(SESSION_COOKIE_NAME):
        return cookie_token
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip() or None
    return None


def create_auth_router(
    *,
    user_store: UserStore,
    auth_manager: AuthSessionManager,
    session_store: SessionStore,
    settings: Settings = DEFAULT_SETTINGS,
) -> APIRouter:
    """Create the router for PIN auth, first-time setup, and user data controls."""
    router = APIRouter()

    def _status_fields(user: UserRecord, *, unlocked: bool) -> dict[str, object]:
        return {
            "registered": user.is_registered,
            "unlocked": unlocked,
            "native_language": user.native_language,
            "keep_data": user.keep_data_enabled,
            "reset_pin_configured": get_reset_pin(settings) is not None,
        }

    def _issue_cookie(response: Response) -> None:
        token = auth_manager.create_token()
        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=token,
            httponly=True,
            samesite="lax",
            path="/",
        )

    @router.get("/api/auth/status", response_model=AuthStatusResponse)
    def get_auth_status(request: Request) -> AuthStatusResponse:
        user = user_store.get_or_create_user()
        unlocked = user.is_registered and auth_manager.is_valid(extract_session_token(request))
        return AuthStatusResponse(**_status_fields(user, unlocked=unlocked))

    @router.post("/api/auth/setup", response_model=AuthStatusResponse)
    def setup_auth(payload: AuthSetupRequest, response: Response) -> AuthStatusResponse:
        if user_store.get_or_create_user().is_registered:
            raise http_error(
                409,
                "PIN setup has already been completed.",
                "Unlock the app with your existing PIN.",
            )
        try:
            updated = user_store.setup_user(
                pin=payload.pin,
                native_language=payload.native_language,
                keep_data=payload.keep_data,
            )
        except ValueError as exc:
            raise http_error(400, str(exc), "Choose a PIN between 4 and 64 characters.") from exc
        _issue_cookie(response)
        return AuthStatusResponse(**_status_fields(updated, unlocked=True))

    @router.post("/api/auth/unlock", response_model=AuthUnlockResponse)
    def unlock_auth(payload: AuthUnlockRequest, response: Response) -> AuthUnlockResponse:
        unlocked, pin_reset = user_store.unlock_or_reset_with_pin(
            pin=payload.pin,
            configured_reset_pin=get_reset_pin(settings),
        )
        if not unlocked:
            raise http_error(
                401,
                "Incorrect PIN.",
                "Try again, or set RESET_PIN in .env to reset a forgotten PIN.",
            )
        _issue_cookie(response)
        return AuthUnlockResponse(
            **_status_fields(user_store.get_or_create_user(), unlocked=True),
            pin_reset=pin_reset,
        )

    @router.post("/api/auth/reset-pin", response_model=AuthUnlockResponse)
    def reset_pin(payload: AuthResetPinRequest, response: Response) -> AuthUnlockResponse:
        configured_reset = get_reset_pin(settings)
        if configured_reset is None:
            raise http_error(
                400,
                "RESET_PIN is not configured in .env.",
                "Add RESET_PIN=your-reset-pin to .env and restart the backend.",
            )
        try:
            updated = user_store.reset_user_pin(
                provided_reset_pin=payload.reset_pin,
                configured_reset_pin=configured_reset,
                new_pin=payload.new_pin,
            )
        except ValueError as exc:
            status = 401 if "Invalid RESET_PIN" in str(exc) else 400
            raise http_error(
                status,
                str(exc),
                "Check RESET_PIN in .env and choose a new PIN of 4 to 64 characters.",
            ) from exc
        _issue_cookie(response)
        return AuthUnlockResponse(**_status_fields(updated, unlocked=True), pin_reset=True)

    @router.post("/api/auth/lock", response_model=AuthStatusResponse)
    def lock_auth(request: Request, response: Response) -> AuthStatusResponse:
        token = extract_session_token(request)
        if auth_manager.is_valid(token):
            session_store.end_active_session()
        auth_manager.revoke(token)
        response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
        return AuthStatusResponse(**_status_fields(user_store.get_or_create_user(), unlocked=False))

    @router.get("/api/user/settings", response_model=UserSettingsResponse)
    def get_user_settings() -> UserSettingsResponse:
        user = user_store.get_or_create_user()
        return UserSettingsResponse(
            native_language=user.native_language,
            keep_data=user.keep_data_enabled,
        )

    @router.patch("/api/user/settings", response_model=UserSettingsResponse)
    def update_user_settings(payload: UserSettingsUpdateRequest) -> UserSettingsResponse:
        updated = user_store.update_preferences(
            keep_data=payload.keep_data,
            native_language=payload.native_language,
        )
        if payload.keep_data is False:
            session_store.purge_closed_sessions_personal_data()
        return UserSettingsResponse(
            native_language=updated.native_language,
            keep_data=updated.keep_data_enabled,
        )

    @router.post("/api/user/delete-data", response_model=ActiveSessionPayload)
    def delete_user_data() -> ActiveSessionPayload:
        fresh = session_store.delete_all_personal_data()
        return ActiveSessionPayload(
            session=session_store.to_summary(fresh),
            messages=session_store.get_messages(fresh.id),
            sessions=session_store.list_sessions(),
        )

    return router
