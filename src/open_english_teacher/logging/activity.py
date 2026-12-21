"""Activity duration calculation from timestamped user-action logs."""

from collections.abc import Sequence
from datetime import UTC, datetime
from itertools import pairwise


def _parse_utc(ts: str) -> datetime:
    parsed = datetime.fromisoformat(ts)
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def compute_active_minutes(timestamps: Sequence[str], *, max_gap_seconds: float = 180.0) -> float:
    """Sum gaps between consecutive user actions, ignoring gaps over `max_gap_seconds`."""
    if len(timestamps) < 2:
        return 0.0

    ordered = sorted(_parse_utc(ts) for ts in timestamps)
    gaps = [(current - previous).total_seconds() for previous, current in pairwise(ordered)]
    return round(sum(gap for gap in gaps if gap <= max_gap_seconds) / 60.0, 2)
