"""Application logging setup and background speech-model warmup tracking."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Sequence
from time import perf_counter
from typing import Any

logger = logging.getLogger(__name__)


def configure_app_logging(level: int = logging.INFO) -> logging.Logger:
    """Ensure `open_english_teacher` INFO logs are visible under Uvicorn without breaking pytest."""
    pkg_logger = logging.getLogger("open_english_teacher")
    pkg_logger.setLevel(level)
    if not pkg_logger.handlers and not logging.getLogger().handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        )
        pkg_logger.addHandler(handler)
    return pkg_logger


class ModelWarmupTracker:
    """Thread-safe tracker for background speech-model loading on startup."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._loading = False
        self._step: str | None = None

    def snapshot(self) -> tuple[bool, str | None]:
        with self._lock:
            return self._loading, self._step

    def run_steps(self, steps: Sequence[tuple[str, Callable[[], Any]]]) -> None:
        if not steps:
            return
        with self._lock:
            self._loading = True
            self._step = steps[0][0]
        started = perf_counter()
        logger.info("Starting background speech-model warmup (%d step(s))...", len(steps))
        try:
            for step_label, fn in steps:
                with self._lock:
                    self._step = step_label
                try:
                    fn()
                except Exception as exc:
                    logger.warning("Warmup step %r failed: %s", step_label, exc)
        finally:
            with self._lock:
                self._loading = False
                self._step = None
        logger.info("Speech-model warmup finished in %.2fs", perf_counter() - started)

    def start_in_background(
        self, steps: Sequence[tuple[str, Callable[[], Any]]]
    ) -> threading.Thread:
        with self._lock:
            self._loading = bool(steps)
            self._step = steps[0][0] if steps else None
        thread = threading.Thread(
            target=self.run_steps,
            args=(list(steps),),
            name="speech-model-warmup",
            daemon=True,
        )
        thread.start()
        return thread
