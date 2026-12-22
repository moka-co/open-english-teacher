"""Conversation session history, /clear, and chat deletion endpoints."""

from typing import Any

from fastapi import APIRouter

from open_english_teacher.api.errors import http_error
from open_english_teacher.logging import EventLogger, UserActionEvent
from open_english_teacher.sessions import ActiveSessionPayload, SessionRecord, SessionStore


def create_sessions_router(*, session_store: SessionStore, event_logger: EventLogger) -> APIRouter:
    """Create the router for session history, /clear, and deletion."""
    router = APIRouter()

    def build_payload(active: SessionRecord) -> ActiveSessionPayload:
        return ActiveSessionPayload(
            session=session_store.to_summary(active),
            messages=session_store.get_messages(active.id),
            sessions=session_store.list_sessions(),
        )

    def log_and_build(action: str, active: SessionRecord, **metadata: Any) -> ActiveSessionPayload:
        event_logger.log_user_action(
            UserActionEvent(action=action, session_id=active.id, metadata=metadata)
        )
        return build_payload(active)

    @router.get("/api/sessions/current")
    def get_current_session() -> ActiveSessionPayload:
        """Return the active (resumed) session, its messages, and sidebar history."""
        return build_payload(session_store.get_or_create_active_session())

    @router.post("/api/sessions/{session_id}/activate")
    def activate_session(session_id: int) -> ActiveSessionPayload:
        """Switch to a previous conversation from history."""
        try:
            active = session_store.activate_session(session_id)
        except KeyError as exc:
            tip = "Refresh the page to reload your conversation history."
            raise http_error(404, f"Conversation {session_id} was not found.", tip) from exc
        return log_and_build("session_activated", active)

    @router.post("/api/sessions/clear")
    def clear_session() -> ActiveSessionPayload:
        """Archive the active conversation into history and start a new empty chat."""
        return log_and_build("session_cleared", session_store.clear_active_session())

    @router.delete("/api/sessions/{session_id}")
    def delete_session(session_id: int) -> ActiveSessionPayload:
        """Delete a single conversation from history and disk."""
        active = session_store.delete_session(session_id)
        return log_and_build("session_deleted", active, deleted_session_id=session_id)

    @router.delete("/api/sessions")
    def delete_all_sessions() -> ActiveSessionPayload:
        """Delete all saved conversations and open one fresh empty session."""
        return log_and_build("all_sessions_deleted", session_store.delete_all_sessions())

    @router.post("/api/sessions/end")
    def end_active_session() -> dict[str, bool]:
        """Close the active session (e.g. on browser close) and run keep_data=0 cleanup."""
        session_store.end_active_session()
        return {"ended": True}

    return router
