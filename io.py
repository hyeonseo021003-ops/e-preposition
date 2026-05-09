"""Load generated JSON / JSONL datasets."""

from __future__ import annotations

import json
from pathlib import Path

from e_preposition.core.models import AuthEvent, AuthKind, Direction, UnitProfile


def load_units(path: Path) -> list[UnitProfile]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [
        UnitProfile(
            unit_id=u["unit_id"],
            floor=int(u["floor"]),
            auth_id=u["auth_id"],
            age_bucket=u["age_bucket"],
        )
        for u in data
    ]


def load_auth_events(path: Path) -> list[AuthEvent]:
    events: list[AuthEvent] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            events.append(
                AuthEvent(
                    ts_iso=d["ts_iso"],
                    auth_id=d["auth_id"],
                    unit_id=d["unit_id"],
                    floor=int(d["floor"]),
                    travel_time_sec=float(d["travel_time_sec"]),
                    direction=Direction(d["direction"]),
                    kind=AuthKind(d["kind"]),
                    has_luggage=bool(d.get("has_luggage", False)),
                )
            )
    return events


def load_elevator_snapshots(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows
