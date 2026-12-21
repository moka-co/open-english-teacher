"""Activity duration calculation from timestamped user-action logs."""

from collections.abc import Sequence
from datetime import UTC, datetime


def _parse_utc(ts: str) -> datetime:
    normalized = ts[:-1] + "+00:00" if ts.endswith("Z") else ts
    parsed = datetime.fromisoformat(normalized)
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def compute_active_minutes(
    timestamps: Sequence[str],
    *,
    max_gap_seconds: float = 180.0,
) -> float:
    """Sum gaps between consecutive user actions, ignoring gaps over `max_gap_seconds`."""
    if len(timestamps) < 2:
        return 0.0

    ordered = sorted(_parse_utc(ts) for ts in timestamps)
    total_seconds = 0.0
    for previous, current in zip(ordered, ordered[1:], strict=False):
        delta = (current - previous).total_seconds()
        if 0.0 <= delta <= max_gap_seconds:
            total_seconds += delta

    return round(total_seconds / 60.0, 2)
