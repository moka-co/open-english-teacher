"""Health and configuration status endpoints."""

from fastapi import APIRouter

from open_english_teacher.api.schemas import ModelWarmupStatusResponse, StatusResponse
from open_english_teacher.llm import OpenRouterConfigError, get_openrouter_api_key
from open_english_teacher.warmup import ModelWarmupTracker


def create_status_router(
    *,
    model_name: str,
    warmup_tracker: ModelWarmupTracker | None = None,
) -> APIRouter:
    """Create the router for health, model-warmup, and OpenRouter status checks."""
    router = APIRouter()

    @router.get("/health")
    def health() -> dict[str, str]:
        """Return service health status."""
        return {"status": "ok"}

    @router.get("/api/status")
    def status() -> StatusResponse:
        """Return whether OpenRouter API credentials are configured."""
        try:
            get_openrouter_api_key()
            configured = True
        except OpenRouterConfigError:
            configured = False
        return StatusResponse(configured=configured, model=model_name)

    @router.get("/api/status/models")
    def models_status() -> ModelWarmupStatusResponse:
        """Return whether local speech models are warming up in the background."""
        if warmup_tracker is None:
            return ModelWarmupStatusResponse(loading=False, step=None)
        loading, step = warmup_tracker.snapshot()
        return ModelWarmupStatusResponse(loading=loading, step=step)

    return router
