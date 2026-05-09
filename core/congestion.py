"""Time-of-day × floor congestion weights from historical auth events."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from e_preposition.core.models import AuthEvent


def _hour_from_iso(ts_iso: str) -> int:
    return datetime.fromisoformat(ts_iso.replace("Z", "+00:00")).hour


def build_floor_hour_weights(events: list[AuthEvent]) -> dict[tuple[int, int], float]:
    """Count auths per (hour, floor); caller normalizes to W."""
    counts: dict[tuple[int, int], int] = defaultdict(int)
    for ev in events:
        h = _hour_from_iso(ev.ts_iso)
        counts[(h, ev.floor)] += 1
    return {k: float(v) for k, v in counts.items()}


def normalized_weight(
    weights: dict[tuple[int, int], float],
    hour: int,
    floor: int,
    epsilon: float = 1e-6,
) -> float:
    """W for (hour, floor): normalized across all floors at that hour, min epsilon."""
    slice_vals = [w for (h, _), w in weights.items() if h == hour]
    if not slice_vals:
        return 1.0
    max_v = max(slice_vals) if slice_vals else 1.0
    raw = weights.get((hour, floor), epsilon)
    return max(epsilon, raw / max(max_v, epsilon))
