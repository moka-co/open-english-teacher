"""Frontend user-action logging endpoint."""

from fastapi import APIRouter

from open_english_teacher.api.schemas import ActionLogRequest, ActionLogResponse
from open_english_teacher.logging import EventLogger, UserActionEvent


def create_events_router(*, event_logger: EventLogger) -> APIRouter:
    """Create the router for recording user-action events."""
    router = APIRouter()

    @router.post("/api/events/action", status_code=201, response_model=ActionLogResponse)
    def log_action(request: ActionLogRequest) -> ActionLogResponse:
        """Persist a single user-action event to JSONL logs."""
        event = UserActionEvent(
            action=request.action,
            session_id=request.session_id,
            metadata=request.metadata,
        )
        event_logger.log_user_action(event)
        return ActionLogResponse(logged=True, timestamp=event.timestamp)

    return router
