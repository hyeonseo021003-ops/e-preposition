from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal


class Direction(str, Enum):
    UP = "up"
    DOWN = "down"


class AuthKind(str, Enum):
    RESIDENT = "resident"
    GUEST_CODE = "guest_code"


@dataclass
class UnitProfile:
    unit_id: str
    floor: int
    auth_id: str
    age_bucket: Literal["young", "mid", "senior"]


@dataclass
class BuildingConfig:
    num_floors: int = 20
    lobby_floor: int = 1
    lobby_to_entrance_m: float = 15.0
    floor_height_m: float = 3.0
    num_cars: int = 2
    default_walk_sec: float = 12.0
    max_pre_wait_sec: float = 30.0
    ma_window: int = 10


@dataclass
class AuthEvent:
    """Single door auth → used for MA and scheduling."""

    ts_iso: str
    auth_id: str
    unit_id: str
    floor: int
    travel_time_sec: float
    direction: Direction
    kind: AuthKind
    has_luggage: bool = False


@dataclass
class ElevatorCarState:
    car_id: int
    floor: float
    door_open: bool
    destinations: list[int] = field(default_factory=list)
    velocity_floors_per_sec: float = 1.0


@dataclass
class ElevatorSnapshot:
    ts_iso: str
    cars: list[dict[str, Any]]


@dataclass
class PLCCommand:
    action: Literal["idle_lobby", "register_destination", "cancel_pre_wait"]
    car_id: int
    floor: int | None = None
    reason: str | None = None
