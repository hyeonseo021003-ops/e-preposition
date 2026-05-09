"""Weighted priority P = W / D and multi-car assignment."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

from e_preposition.core.congestion import _hour_from_iso, build_floor_hour_weights, normalized_weight
from e_preposition.core.exceptions import MAX_PRE_WAIT_SEC, MIN_FLOOR_DISTANCE
from e_preposition.core.models import AuthEvent, AuthKind, BuildingConfig, ElevatorCarState, PLCCommand
from e_preposition.core.walking_ma import moving_average_sec

if TYPE_CHECKING:
    pass


@dataclass
class ScheduleResult:
    commands: list[PLCCommand]
    passive: bool
    predicted_walk_sec: float
    chosen_car_id: int | None


def _typical_hours_for_auth(
    past_events: list[AuthEvent],
    auth_id: str,
    top_k: int = 8,
) -> set[int]:
    hours: list[int] = []
    for ev in past_events:
        if ev.auth_id == auth_id:
            hours.append(_hour_from_iso(ev.ts_iso))
    if not hours:
        return set(range(24))
    freq: dict[int, int] = {}
    for h in hours:
        freq[h] = freq.get(h, 0) + 1
    ranked = sorted(freq.keys(), key=lambda x: -freq[x])
    return set(ranked[:top_k])


def is_passive_mode(event: AuthEvent, past_events: list[AuthEvent]) -> bool:
    if event.kind == AuthKind.GUEST_CODE:
        return True
    hour = _hour_from_iso(event.ts_iso)
    typical = _typical_hours_for_auth(past_events, event.auth_id)
    if hour not in typical:
        return True
    return False


def eta_to_lobby_sec(car: ElevatorCarState, lobby_floor: int) -> float:
    dist = abs(car.floor - lobby_floor)
    v = max(car.velocity_floors_per_sec, 0.1)
    return dist / v


def choose_car(
    cars: list[ElevatorCarState],
    event: AuthEvent,
    weights: dict[tuple[int, int], float],
    lobby_floor: int,
) -> tuple[int, float] | None:
    """Return (car_id, priority_P) for best car, or None if no cars."""
    if not cars:
        return None
    hour = _hour_from_iso(event.ts_iso)
    dest_floor = event.floor
    w = normalized_weight(weights, hour, dest_floor)
    best: tuple[int, float, float] | None = None  # car_id, P, eta
    for car in cars:
        d = max(MIN_FLOOR_DISTANCE, abs(car.floor - lobby_floor))
        p = w / d
        eta = eta_to_lobby_sec(car, lobby_floor)
        if best is None:
            best = (car.car_id, p, eta)
            continue
        _, p_best, eta_best = best
        if p > p_best + 1e-9:
            best = (car.car_id, p, eta)
        elif abs(p - p_best) < 1e-9 and eta < eta_best:
            best = (car.car_id, p, eta)
    if best is None:
        return None
    return best[0], best[1]


def schedule_for_auth(
    event: AuthEvent,
    cars: list[ElevatorCarState],
    past_events: list[AuthEvent],
    travel_history_by_auth: dict[str, list[float]],
    building: BuildingConfig,
) -> ScheduleResult:
    weights = build_floor_hour_weights(past_events)
    default_walk = building.default_walk_sec
    hist = travel_history_by_auth.get(event.auth_id, [])
    predicted = moving_average_sec(hist, building.ma_window, default_walk)

    if is_passive_mode(event, past_events):
        return ScheduleResult(
            commands=[],
            passive=True,
            predicted_walk_sec=predicted,
            chosen_car_id=None,
        )

    chosen = choose_car(cars, event, weights, building.lobby_floor)
    if chosen is None:
        return ScheduleResult(
            commands=[],
            passive=False,
            predicted_walk_sec=predicted,
            chosen_car_id=None,
        )
    car_id, _ = chosen
    cmds: list[PLCCommand] = [
        PLCCommand(action="idle_lobby", car_id=car_id, floor=building.lobby_floor),
        PLCCommand(
            action="register_destination",
            car_id=car_id,
            floor=event.floor,
            reason="pre_register_home_floor",
        ),
    ]
    if predicted > MAX_PRE_WAIT_SEC:
        cmds.append(
            PLCCommand(
                action="cancel_pre_wait",
                car_id=car_id,
                floor=None,
                reason="predicted_walk_exceeds_max_pre_wait",
            )
        )
    return ScheduleResult(
        commands=cmds,
        passive=False,
        predicted_walk_sec=predicted,
        chosen_car_id=car_id,
    )
