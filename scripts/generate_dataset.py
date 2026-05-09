"""
Generate synthetic 50-unit building, 1-week auth log, and elevator snapshots.

Run from repo root:
  python -m e_preposition.scripts.generate_dataset
Or:
  cd e_preposition && python -m scripts.generate_dataset  # if PYTHONPATH set
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from e_preposition.core.models import (
    AuthEvent,
    AuthKind,
    BuildingConfig,
    Direction,
    ElevatorSnapshot,
    UnitProfile,
)

WEEK_START = datetime(2026, 4, 13, 0, 0, 0, tzinfo=timezone.utc)


def _auth_id_for_unit(unit_id: str) -> str:
    h = hashlib.sha256(f"unit:{unit_id}".encode()).hexdigest()[:16]
    return f"a_{h}"


def _hour_weight(hour: int) -> float:
    """Higher weight during commute peaks."""
    if 7 <= hour < 9:
        return 0.35
    if 17 <= hour < 20:
        return 0.30
    if 11 <= hour < 14:
        return 0.12
    if 20 <= hour < 23:
        return 0.10
    if 6 <= hour < 7:
        return 0.05
    return 0.02


def _sample_hour(rng: random.Random) -> int:
    table = [(h, _hour_weight(h)) for h in range(24)]
    total = sum(w for _, w in table)
    r = rng.random() * total
    acc = 0.0
    for h, w in table:
        acc += w
        if r <= acc:
            return h
    return 23


def _travel_time_sec(
    rng: random.Random,
    building: BuildingConfig,
    age: str,
    luggage: bool,
) -> float:
    base_m = building.lobby_to_entrance_m
    walk_m_s = 1.2 + rng.random() * 0.4
    sec = base_m / walk_m_s + rng.gauss(0, 2.0)
    if age == "senior":
        sec += rng.uniform(5, 15)
    elif age == "mid":
        sec += rng.uniform(0, 5)
    if luggage:
        sec += rng.uniform(3, 10)
    return max(4.0, sec)


def _direction_for_hour(rng: random.Random, hour: int) -> Direction:
    if 6 <= hour < 11:
        return Direction.UP if rng.random() < 0.75 else Direction.DOWN
    if 16 <= hour < 22:
        return Direction.DOWN if rng.random() < 0.7 else Direction.UP
    return Direction.UP if rng.random() < 0.5 else Direction.DOWN


def generate_units(rng: random.Random, n: int, num_floors: int) -> list[UnitProfile]:
    units: list[UnitProfile] = []
    pairs: set[tuple[int, int]] = set()
    while len(pairs) < n:
        floor = rng.randint(2, num_floors)
        line = rng.randint(1, 15)
        pairs.add((floor, line))
    floor_line = list(pairs)
    rng.shuffle(floor_line)
    for floor, line in floor_line[:n]:
        unit_id = f"{floor:02d}{line:02d}"
        age = rng.choices(
            ["young", "mid", "senior"],
            weights=[0.35, 0.45, 0.20],
        )[0]
        units.append(
            UnitProfile(
                unit_id=unit_id,
                floor=floor,
                auth_id=_auth_id_for_unit(unit_id),
                age_bucket=age,  # type: ignore[arg-type]
            )
        )
    return units


def generate_auth_week(
    rng: random.Random,
    units: list[UnitProfile],
    building: BuildingConfig,
    events_per_day_mean: float = 85.0,
) -> list[AuthEvent]:
    events: list[AuthEvent] = []
    for day in range(7):
        day_start = WEEK_START + timedelta(days=day)
        n_day = max(20, int(rng.gauss(events_per_day_mean, 12)))
        for _ in range(n_day):
            u = rng.choice(units)
            hour = _sample_hour(rng)
            minute = rng.randint(0, 59)
            second = rng.randint(0, 59)
            ts = day_start.replace(hour=hour, minute=minute, second=second, microsecond=0)
            luggage = rng.random() < 0.12
            kind = AuthKind.GUEST_CODE if rng.random() < 0.06 else AuthKind.RESIDENT
            events.append(
                AuthEvent(
                    ts_iso=ts.isoformat(),
                    auth_id=u.auth_id,
                    unit_id=u.unit_id,
                    floor=u.floor,
                    travel_time_sec=_travel_time_sec(rng, building, u.age_bucket, luggage),
                    direction=_direction_for_hour(rng, hour),
                    kind=kind,
                    has_luggage=luggage,
                )
            )
    events.sort(key=lambda e: e.ts_iso)
    return events


def _snapshot_at(
    ts_iso: str,
    cars_floor: list[tuple[int, float, bool, list[int]]],
) -> ElevatorSnapshot:
    cars = []
    for car_id, fl, door, dests in cars_floor:
        cars.append(
            {
                "car_id": car_id,
                "floor": fl,
                "door_open": door,
                "destinations": list(dests),
                "velocity_floors_per_sec": 1.0,
            }
        )
    return ElevatorSnapshot(ts_iso=ts_iso, cars=cars)


def generate_snapshots_along_events(
    rng: random.Random,
    events: list[AuthEvent],
    num_cars: int,
) -> list[ElevatorSnapshot]:
    """Coarse synthetic elevator poses at each auth time (demo replay)."""
    floors = [float(rng.randint(1, 15)) for _ in range(num_cars)]
    snaps: list[ElevatorSnapshot] = []
    for ev in events:
        for i in range(num_cars):
            if rng.random() < 0.15:
                floors[i] = max(1.0, min(20.0, floors[i] + rng.choice([-1.0, 1.0, 0.0])))
        door_any = rng.random() < 0.08
        cars_data = []
        for i in range(num_cars):
            dests = []
            if rng.random() < 0.2:
                dests = [rng.randint(2, 20)]
            cars_data.append((i, floors[i], door_any and i == 0, dests))
        snaps.append(_snapshot_at(ev.ts_iso, cars_data))
    return snaps


def _serialize_auth(ev: AuthEvent) -> dict:
    d = asdict(ev)
    d["direction"] = ev.direction.value
    d["kind"] = ev.kind.value
    return d


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "data",
    )
    args = parser.parse_args()
    rng = random.Random(args.seed)
    building = BuildingConfig()
    units = generate_units(rng, 50, building.num_floors)
    events = generate_auth_week(rng, units, building)
    snaps = generate_snapshots_along_events(rng, events, building.num_cars)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    units_path = args.out_dir / "units.json"
    auth_path = args.out_dir / "auth_week.jsonl"
    snap_path = args.out_dir / "elevator_snapshots.jsonl"

    units_path.write_text(
        json.dumps([asdict(u) for u in units], indent=2),
        encoding="utf-8",
    )
    with auth_path.open("w", encoding="utf-8") as f:
        for ev in events:
            f.write(json.dumps(_serialize_auth(ev)) + "\n")
    with snap_path.open("w", encoding="utf-8") as f:
        for s in snaps:
            f.write(json.dumps({"ts_iso": s.ts_iso, "cars": s.cars}) + "\n")

    print(f"Wrote {units_path} ({len(units)} units)")
    print(f"Wrote {auth_path} ({len(events)} events)")
    print(f"Wrote {snap_path} ({len(snaps)} snapshots)")


if __name__ == "__main__":
    main()
