"""Moving average for predicted walking time (lobby arrival)."""

from __future__ import annotations


def moving_average_sec(
    recent_travel_times_sec: list[float],
    window: int,
    default_sec: float,
) -> float:
    if not recent_travel_times_sec:
        return default_sec
    tail = recent_travel_times_sec[-window:]
    return sum(tail) / len(tail)
