"""Health and configuration status endpoints."""

from fastapi import APIRouter

from open_english_teacher.api.schemas import StatusResponse
from open_english_teacher.llm import OpenRouterConfigError, get_openrouter_api_key


def create_status_router(*, model_name: str) -> APIRouter:
    """Create the router for health and OpenRouter status checks."""
    router = APIRouter()

    @router.get("/health")
    def health() -> dict[str, str]:
        """Return service health status."""
        return {"status": "ok"}

    @router.get("/api/status", response_model=StatusResponse)
    def status() -> StatusResponse:
        """Return whether OpenRouter API credentials are configured."""
        try:
            get_openrouter_api_key()
            configured = True
        except OpenRouterConfigError:
            configured = False
        return StatusResponse(configured=configured, model=model_name)

    return router
