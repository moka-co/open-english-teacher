"""Pydantic request and response schemas for the tutor API."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints


class ChatMessageInput(BaseModel):
    """Single chat message sent from the frontend."""

    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ChatRequest(BaseModel):
    """Request payload for the tutor chat endpoint."""

    messages: list[ChatMessageInput] = Field(min_length=1)


class ChatResponse(BaseModel):
    """Response payload returned by the tutor chat endpoint."""

    reply: str
    model: str


class StatusResponse(BaseModel):
    """Configuration readiness payload."""

    configured: bool
    model: str


class VoiceChatRequest(BaseModel):
    """Request payload for the voice chat endpoint."""

    audio_base64: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    messages: list[ChatMessageInput] = Field(default_factory=list)


class VoiceChatResponse(BaseModel):
    """Response payload returned by the voice chat endpoint."""

    reply: str
    audio_path: str
    model: str
