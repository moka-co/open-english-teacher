"""Modular FastAPI API routers and schemas."""

from open_english_teacher.api.routes_chat import create_chat_router
from open_english_teacher.api.routes_events import create_events_router
from open_english_teacher.api.routes_sessions import create_sessions_router
from open_english_teacher.api.routes_status import create_status_router
from open_english_teacher.api.routes_voice import create_voice_router

__all__ = [
    "create_chat_router",
    "create_events_router",
    "create_sessions_router",
    "create_status_router",
    "create_voice_router",
]
