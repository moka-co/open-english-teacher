"""Pydantic request and response schemas for the FastAPI layer."""

from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    Field,
    SerializerFunctionWrapHandler,
    StringConstraints,
    model_serializer,
)

from open_english_teacher.config import Difficulty
from open_english_teacher.pronunciation.models import WordScore


class ChatMessageInput(BaseModel):
    """Single chat message sent from the frontend."""

    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ChatRequest(BaseModel):
    """Request payload for the tutor chat endpoint."""

    messages: list[ChatMessageInput] = Field(min_length=1)
    session_id: int | None = None
    topic: str | None = None
    difficulty: Difficulty | None = None


class PracticeOptionsResponse(BaseModel):
    """Available B2 themes and difficulty levels for the practice screen."""

    themes: list[str]
    difficulties: list[Difficulty]


class ChatResponse(BaseModel):
    """Response payload returned by the tutor chat endpoint."""

    reply: str
    model: str
    session_id: int | None = None
    examples: list[str] | None = None


class StatusResponse(BaseModel):
    """Configuration readiness payload."""

    configured: bool
    model: str


class ActionLogRequest(BaseModel):
    """Request payload for recording a frontend user-action event."""

    action: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    session_id: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ActionLogResponse(BaseModel):
    """Response returned when a user-action event is persisted."""

    logged: bool
    timestamp: str


class VoiceChatRequest(BaseModel):
    """Request payload for the voice chat endpoint."""

    audio_base64: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    messages: list[ChatMessageInput] = Field(default_factory=list)
    session_id: int | None = None
    topic: str | None = None
    difficulty: Difficulty | None = None


class VoiceTranscribeRequest(BaseModel):
    """Request payload for the quick transcript endpoint."""

    audio_base64: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class VoiceTranscribeResponse(BaseModel):
    """What was said, or null if it could not be transcribed."""

    transcript: str | None = None


class VoiceChatResponse(BaseModel):
    """Response payload returned by the voice chat endpoint."""

    reply: str
    transcript: str | None = None
    audio_path: str
    model: str
    pronunciation_status: Literal["checked", "no_english", "unavailable"]
    words: list[WordScore] = Field(default_factory=list)
    examples: list[str] | None = None

    @model_serializer(mode="wrap")
    def _omit_missing_examples(self, handler: SerializerFunctionWrapHandler) -> dict[str, object]:
        data = handler(self)
        if self.examples is None:
            data.pop("examples", None)
        return data
