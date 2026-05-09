"""Shared scenario dict for pygame and web sim (keeps scheduling in one place)."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from e_preposition.core.models import BuildingConfig, ElevatorCarState
from e_preposition.core.scheduler import eta_to_lobby_sec, schedule_for_auth
from e_preposition.io import load_auth_events, load_elevator_snapshots


def _cars_from_row(row: dict) -> list[ElevatorCarState]:
    return [
        ElevatorCarState(
            car_id=int(c["car_id"]),
            floor=float(c["floor"]),
            door_open=bool(c["door_open"]),
            destinations=list(c.get("destinations", [])),
            velocity_floors_per_sec=float(c.get("velocity_floors_per_sec", 1.0)),
        )
        for c in row["cars"]
    ]


def _history_before(events, index: int) -> dict[str, list[float]]:
    h: dict[str, list[float]] = {}
    for ev in events[:index]:
        h.setdefault(ev.auth_id, []).append(ev.travel_time_sec)
    return h


def _car_by_id(cars: list[ElevatorCarState], cid: int | None) -> ElevatorCarState | None:
    if cid is None:
        return cars[0] if cars else None
    for c in cars:
        if c.car_id == cid:
            return c
    return cars[0] if cars else None


def build_scenario_dict(
    event_index: int,
    data_dir: Path | None = None,
    time_scale: float = 0.12,
) -> dict:
    root = Path(__file__).resolve().parent.parent / "data"
    ddir = data_dir or root
    events = load_auth_events(ddir / "auth_week.jsonl")
    snaps = load_elevator_snapshots(ddir / "elevator_snapshots.jsonl")
    building = BuildingConfig()
    idx = max(0, min(event_index, len(events) - 1))
    ev = events[idx]
    snap = snaps[idx] if idx < len(snaps) else snaps[-1]
    cars_initial = _cars_from_row(snap)
    past = events[:idx]
    hist = _history_before(events, idx)
    sched = schedule_for_auth(ev, cars_initial, past, hist, building)

    lobby = building.lobby_floor
    chosen = _car_by_id(cars_initial, sched.chosen_car_id if not sched.passive else None)
    eta = eta_to_lobby_sec(chosen, lobby) if chosen is not None else 0.0
    walk = ev.travel_time_sec
    dur_car = max(0.8, eta * time_scale)
    dur_walk = max(1.0, walk * time_scale)
    start_c = _car_by_id(cars_initial, sched.chosen_car_id)
    start_floor = float(start_c.floor) if start_c is not None else 1.0

    if cars_initial and not sched.passive and sched.chosen_car_id is not None:
        phase0 = "CAR_TO_LOBBY"
    else:
        phase0 = "PERSON_WALK"

    display_car = chosen or (cars_initial[0] if cars_initial else None)
    align_start = float(display_car.floor) if display_car else float(lobby)
    v_ride = float(display_car.velocity_floors_per_sec) if display_car else 1.0
    dest_floor = int(ev.floor)
    needs_align = abs(align_start - float(lobby)) > 0.05 and phase0 == "PERSON_WALK"
    dur_align = max(0.45, abs(align_start - lobby) / max(v_ride, 0.1) * time_scale)
    dur_ride = max(1.2, abs(dest_floor - lobby) / max(v_ride, 0.1) * time_scale)
    dur_close = 0.35
    dur_dest_open = 1.0

    return {
        "num_floors": building.num_floors,
        "lobby": lobby,
        # Top-level duplicates so older clients / partial JSON still show counts.
        "event_index": idx,
        "total_events": len(events),
        "meta": {
            "event_index": idx,
            "total_events": len(events),
            "ts_iso": ev.ts_iso,
        },
        "event": {
            "unit_id": ev.unit_id,
            "floor": ev.floor,
            "kind": ev.kind.value,
            "travel_time_sec": ev.travel_time_sec,
        },
        "sched": {
            "passive": sched.passive,
            "chosen_car_id": sched.chosen_car_id,
            "predicted_walk_sec": sched.predicted_walk_sec,
        },
        "cars_initial": [asdict(c) for c in cars_initial],
        "animation": {
            "phase0": phase0,
            "start_floor": start_floor,
            "lobby": lobby,
            "dur_car_sec": dur_car,
            "dur_walk_sec": dur_walk,
            "chosen_car_id": sched.chosen_car_id,
            "dest_floor": dest_floor,
            "dur_align_sec": dur_align,
            "needs_align": needs_align,
            "align_start_floor": align_start,
            "dur_close_sec": dur_close,
            "dur_ride_sec": dur_ride,
            "dur_dest_open_sec": dur_dest_open,
            "ride_velocity": v_ride,
        },
    }
