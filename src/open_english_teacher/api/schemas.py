"""Pydantic request and response schemas for the FastAPI layer."""

from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    Field,
    SerializerFunctionWrapHandler,
    StringConstraints,
    model_serializer,
)

from open_english_teacher.config import Difficulty, NativeLanguage
from open_english_teacher.pronunciation.models import WordScore

FocusWord = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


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
    focus_words: list[FocusWord] = Field(default_factory=list, max_length=5)


class PracticeOptionsResponse(BaseModel):
    """Available B2 themes and difficulty levels for the practice screen."""

    themes: list[str]
    difficulties: list[Difficulty]


class CurrentSentenceItem(BaseModel):
    """The sentence waiting to be read aloud in a chat."""

    id: int
    topic: str
    text: str
    difficulty: Difficulty
    is_review: bool
    attempt: int
    max_attempts: int


class CurrentPracticeResponse(BaseModel):
    """Response payload for GET /api/practice/current."""

    sentence: CurrentSentenceItem | None = None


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


class ModelWarmupStatusResponse(BaseModel):
    """Startup speech-model warmup status."""

    loading: bool
    step: str | None = None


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
    stream: bool = False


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
    practice_passed: bool | None = None
    keep_practising: list[str] | None = None

    @model_serializer(mode="wrap")
    def _omit_missing_examples(self, handler: SerializerFunctionWrapHandler) -> dict[str, object]:
        data = handler(self)
        for optional_field in ("examples", "practice_passed", "keep_practising"):
            if getattr(self, optional_field) is None:
                data.pop(optional_field, None)
        return data


class ReviewCardItem(BaseModel):
    """One due review flashcard."""

    id: int
    topic: str
    text: str
    difficulty: Difficulty
    wrong_words: list[str]
    review_step: int
    interval_label: str
    next_review_at: str
    attempts_today: int
    max_attempts_per_day: int
    remaining_attempts_today: int


class ReviewQueueResponse(BaseModel):
    """Response payload for GET /api/review/due."""

    due_cards: list[ReviewCardItem]
    upcoming_count: int
    next_due_at: str | None = None


class ReviewAttemptRequest(BaseModel):
    """Request payload for POST /api/review/{sentence_id}/attempt."""

    audio_base64: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    session_id: int | None = None


class ReviewAttemptResponse(BaseModel):
    """Response payload for POST /api/review/{sentence_id}/attempt."""

    card_id: int
    passed: bool
    outcome: Literal["advanced", "completed", "retry", "stepped_back", "unscored"]
    feedback: str
    audio_path: str
    pronunciation_status: Literal["checked", "no_english", "unavailable"]
    words: list[WordScore] = Field(default_factory=list)
    examples: list[str] = Field(default_factory=list)
    attempt_today: int
    remaining_attempts_today: int
    updated_card: ReviewCardItem | None = None


class SessionStatsSummary(BaseModel):
    """Per-session statistics summary."""

    session_id: int
    title: str
    started_at: str
    ended_at: str | None = None
    is_active: bool
    new_words_learned: int
    words_corrected: int
    minutes_active: float


class OverallStatsSummary(BaseModel):
    """Aggregated all-time statistics across sessions and B2 First topics."""

    total_sessions: int
    new_words_learned: int
    words_corrected: int
    minutes_active: float
    completed_topics: int
    total_topics: int
    missing_topics: int
    total_learned_sentences: int
    total_target_sentences: int
    new_sentences_this_week: int = 0


class TopicProgressItem(BaseModel):
    """Progress against the study plan for a single B2 First topic."""

    topic: str
    learned_sentences: int
    target_sentences: int
    remaining_sentences: int
    completed: bool
    easy_learned: int
    easy_target: int
    medium_learned: int
    medium_target: int
    hard_learned: int
    hard_target: int


class DifficultWordItem(BaseModel):
    """Word with recorded pronunciation errors."""

    word: str
    phonemes: str
    status: Literal["unseen", "learned", "wrong", "corrected"]
    times_wrong: int


class StatisticsResponse(BaseModel):
    """Response payload for GET /api/statistics."""

    last_session: SessionStatsSummary | None = None
    current_session: SessionStatsSummary | None = None
    totals: OverallStatsSummary
    topics: list[TopicProgressItem]
    missing_topics: list[str]
    difficult_words: list[DifficultWordItem]


class AuthStatusResponse(BaseModel):
    """Response payload for GET /api/auth/status and POST /api/auth/setup|lock."""

    registered: bool
    unlocked: bool
    native_language: NativeLanguage
    keep_data: bool
    reset_pin_configured: bool


class AuthSetupRequest(BaseModel):
    """Request payload for POST /api/auth/setup."""

    pin: str
    native_language: Literal["italian", "generic"]
    keep_data: bool = True


class AuthUnlockRequest(BaseModel):
    """Request payload for POST /api/auth/unlock."""

    pin: str


class AuthResetPinRequest(BaseModel):
    """Request payload for POST /api/auth/reset-pin."""

    reset_pin: str
    new_pin: str


class AuthUnlockResponse(AuthStatusResponse):
    """Response payload for POST /api/auth/unlock and POST /api/auth/reset-pin."""

    pin_reset: bool = False


class UserSettingsResponse(BaseModel):
    """Response payload for GET/PATCH /api/user/settings."""

    native_language: NativeLanguage
    keep_data: bool


class UserSettingsUpdateRequest(BaseModel):
    """Request payload for PATCH /api/user/settings."""

    native_language: NativeLanguage | None = None
    keep_data: bool | None = None
