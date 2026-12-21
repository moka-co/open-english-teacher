from open_english_teacher.logging.activity import compute_active_minutes


def test_compute_active_minutes_when_empty_or_single_event_returns_zero() -> None:
    # Arrange
    empty: list[str] = []
    single = ["2026-12-21T10:00:00Z"]

    # Act
    empty_minutes = compute_active_minutes(empty)
    single_minutes = compute_active_minutes(single)

    # Assert
    assert empty_minutes == 0.0
    assert single_minutes == 0.0


def test_compute_active_minutes_when_gaps_exceed_three_minutes_ignores_long_gaps() -> None:
    # Arrange
    timestamps = [
        "2026-12-21T10:00:00Z",
        "2026-12-21T10:01:30Z",  # +90s (counted)
        "2026-12-21T10:04:30Z",  # +180s (counted, exactly 3 min)
        "2026-12-21T10:15:00Z",  # +630s (>3 min, ignored)
        "2026-12-21T10:16:00Z",  # +60s (counted)
    ]

    # Act
    minutes = compute_active_minutes(timestamps)

    # Assert
    assert minutes == 5.5
