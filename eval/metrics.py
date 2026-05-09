"""Analytic lobby wait: baseline vs pre-positioning."""

from __future__ import annotations

from dataclasses import dataclass

from e_preposition.core.exceptions import MAX_PRE_WAIT_SEC
from e_preposition.core.models import AuthEvent, BuildingConfig, ElevatorCarState, PLCCommand
from e_preposition.core.scheduler import eta_to_lobby_sec, is_passive_mode, schedule_for_auth


@dataclass
class WaitPair:
    baseline_wait_sec: float
    pre_wait_sec: float
    passive: bool


def _cars_from_snapshot_row(row: dict) -> list[ElevatorCarState]:
    cars: list[ElevatorCarState] = []
    for c in row["cars"]:
        cars.append(
            ElevatorCarState(
                car_id=int(c["car_id"]),
                floor=float(c["floor"]),
                door_open=bool(c["door_open"]),
                destinations=list(c.get("destinations", [])),
                velocity_floors_per_sec=float(c.get("velocity_floors_per_sec", 1.0)),
            )
        )
    return cars


def baseline_wait_sec(car: ElevatorCarState, lobby_floor: int) -> float:
    """User calls elevator only after walking to lobby; car assumed idle until then."""
    return eta_to_lobby_sec(car, lobby_floor)


def pre_wait_sec(
    car: ElevatorCarState,
    lobby_floor: int,
    walk_sec: float,
) -> float:
    """Car dispatched to lobby at auth; user walks `walk_sec`."""
    eta = eta_to_lobby_sec(car, lobby_floor)
    return max(0.0, eta - walk_sec)


def has_cancel(cmds: list[PLCCommand]) -> bool:
    return any(c.action == "cancel_pre_wait" for c in cmds)


def _best_baseline_wait(cars: list[ElevatorCarState], lobby_floor: int) -> float:
    if not cars:
        return 0.0
    return min(baseline_wait_sec(c, lobby_floor) for c in cars)


def wait_pair_for_event(
    event: AuthEvent,
    past_events: list[AuthEvent],
    snapshot_row: dict,
    travel_history: dict[str, list[float]],
    building: BuildingConfig,
) -> WaitPair:
    cars = _cars_from_snapshot_row(snapshot_row)
    passive = is_passive_mode(event, past_events)
    walk = event.travel_time_sec
    if not cars:
        return WaitPair(0.0, 0.0, passive)
    base_best = _best_baseline_wait(cars, building.lobby_floor)
    if passive:
        return WaitPair(base_best, base_best, True)

    res = schedule_for_auth(event, cars, past_events, travel_history, building)
    if res.chosen_car_id is None:
        return WaitPair(base_best, base_best, False)
    chosen = next(c for c in cars if c.car_id == res.chosen_car_id)
    base_chosen = baseline_wait_sec(chosen, building.lobby_floor)
    if has_cancel(res.commands) or res.predicted_walk_sec > MAX_PRE_WAIT_SEC:
        return WaitPair(base_chosen, base_chosen, False)
    pre = pre_wait_sec(chosen, building.lobby_floor, walk)
    return WaitPair(base_chosen, pre, False)
