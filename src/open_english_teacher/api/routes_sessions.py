"""Conversation session history, /clear, and chat deletion endpoints."""

from fastapi import APIRouter, HTTPException

from open_english_teacher.logging import EventLogger, UserActionEvent
from open_english_teacher.sessions import ActiveSessionPayload, SessionRecord, SessionStore


def _build_payload(store: SessionStore, active: SessionRecord) -> ActiveSessionPayload:
    return ActiveSessionPayload(
        session=store.to_summary(active),
        messages=store.get_messages(active.id),
        sessions=store.list_sessions(),
    )


def create_sessions_router(
    *,
    session_store: SessionStore,
    event_logger: EventLogger,
) -> APIRouter:
    """Create the router for session history, /clear, and deletion."""
    router = APIRouter()

    @router.get("/api/sessions/current", response_model=ActiveSessionPayload)
    def get_current_session() -> ActiveSessionPayload:
        """Return the active (resumed) session, its messages, and sidebar history."""
        active = session_store.get_or_create_active_session()
        return _build_payload(session_store, active)

    @router.post("/api/sessions/{session_id}/activate", response_model=ActiveSessionPayload)
    def activate_session(session_id: int) -> ActiveSessionPayload:
        """Switch to a previous conversation from history."""
        try:
            active = session_store.activate_session(session_id)
        except KeyError as exc:
            raise HTTPException(
                status_code=404,
                detail={
                    "message": f"Conversation {session_id} was not found.",
                    "tip": "Refresh the page to reload your conversation history.",
                },
            ) from exc

        event_logger.log_user_action(
            UserActionEvent(action="session_activated", session_id=active.id)
        )
        return _build_payload(session_store, active)

    @router.post("/api/sessions/clear", response_model=ActiveSessionPayload)
    def clear_session() -> ActiveSessionPayload:
        """Archive the active conversation into history and start a new empty chat."""
        active = session_store.clear_active_session()
        event_logger.log_user_action(
            UserActionEvent(action="session_cleared", session_id=active.id)
        )
        return _build_payload(session_store, active)

    @router.delete("/api/sessions/{session_id}", response_model=ActiveSessionPayload)
    def delete_session(session_id: int) -> ActiveSessionPayload:
        """Delete a single conversation from history and disk."""
        active = session_store.delete_session(session_id)
        event_logger.log_user_action(
            UserActionEvent(
                action="session_deleted",
                session_id=active.id,
                metadata={"deleted_session_id": session_id},
            )
        )
        return _build_payload(session_store, active)

    @router.delete("/api/sessions", response_model=ActiveSessionPayload)
    def delete_all_sessions() -> ActiveSessionPayload:
        """Delete all saved conversations and open one fresh empty session."""
        active = session_store.delete_all_sessions()
        event_logger.log_user_action(
            UserActionEvent(action="all_sessions_deleted", session_id=active.id)
        )
        return _build_payload(session_store, active)

    return router
