"""
Pygame cutaway: lobby, elevator shaft, doors, lit destination, person walk.

Run from repo root:
  PYTHONPATH=. python -m e_preposition.sim.run

Web (browser): PYTHONPATH=. python -m e_preposition.web
"""

from __future__ import annotations

import argparse
from enum import Enum, auto
from pathlib import Path

import pygame

from e_preposition.core.models import ElevatorCarState
from e_preposition.sim.scenario import build_scenario_dict


class Phase(Enum):
    IDLE = auto()
    CAR_TO_LOBBY = auto()
    PERSON_WALK = auto()
    ALIGN_LOBBY = auto()
    OPEN_BOARD = auto()
    CLOSE_LOBBY = auto()
    RIDE_UP = auto()
    OPEN_DEST = auto()
    END = auto()


DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--event-index", type=int, default=0)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument(
        "--demo-frames",
        type=int,
        default=0,
        help="Exit after N frames (use with SDL_VIDEODRIVER=dummy for smoke test).",
    )
    args = parser.parse_args()

    sc = build_scenario_dict(args.event_index, args.data_dir)
    ev = sc["event"]
    sched = sc["sched"]
    anim = sc["animation"]
    num_floors = sc["num_floors"]
    lobby = sc["lobby"]
    cars_initial = [
        ElevatorCarState(
            car_id=int(c["car_id"]),
            floor=float(c["floor"]),
            door_open=bool(c["door_open"]),
            destinations=list(c.get("destinations", [])),
            velocity_floors_per_sec=float(c.get("velocity_floors_per_sec", 1.0)),
        )
        for c in sc["cars_initial"]
    ]

    pygame.init()
    w, h = 960, 640
    screen = pygame.display.set_mode((w, h))
    pygame.display.set_caption("E-Pre-Positioning (pygame)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("menlo", 18)
    title_font = pygame.font.SysFont("menlo", 22, bold=True)

    floor_h = 24
    shaft_left = 420
    shaft_w = 70
    car_h = 20
    base_y = h - 60

    def floor_to_y(fl: float) -> float:
        return base_y - (fl - lobby) * floor_h

    def _car_by_id(cars: list, cid: int | None) -> ElevatorCarState | None:
        if cid is None:
            return cars[0] if cars else None
        for c in cars:
            if c.car_id == cid:
                return c
        return cars[0] if cars else None

    dur_car = anim["dur_car_sec"]
    dur_walk = anim["dur_walk_sec"]
    dur_align = anim["dur_align_sec"]
    dur_close = anim["dur_close_sec"]
    dur_ride = anim["dur_ride_sec"]
    dur_dest_open = anim["dur_dest_open_sec"]
    dest_floor = float(anim["dest_floor"])
    needs_align = bool(anim["needs_align"])
    align_start = float(anim["align_start_floor"])

    if anim["phase0"] == "CAR_TO_LOBBY":
        phase = Phase.CAR_TO_LOBBY
        car_display_floor = float(anim["start_floor"])
    else:
        phase = Phase.PERSON_WALK
        car_display_floor = align_start

    t_phase = 0.0
    door_open = False
    person_in_car = False
    dest_highlight = ev["floor"]
    person_x = 80.0
    door_x0 = shaft_left - 8
    door_x1 = shaft_left + shaft_w + 8
    cabin_cx = shaft_left + shaft_w / 2

    running = True
    frame = 0
    while running:
        dt_ms = clock.tick(60)
        frame += 1
        if args.demo_frames and frame >= args.demo_frames:
            running = False
        dt = dt_ms / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                phase = Phase.END
                t_phase = 0.0
                car_display_floor = dest_floor
                door_open = True
                person_in_car = True

        if phase == Phase.CAR_TO_LOBBY:
            t_phase += dt
            u = min(1.0, t_phase / dur_car)
            start_c = _car_by_id(cars_initial, anim["chosen_car_id"])
            start_f = float(start_c.floor) if start_c is not None else 1.0
            car_display_floor = start_f + (lobby - start_f) * u
            if u >= 1.0:
                phase = Phase.PERSON_WALK
                t_phase = 0.0
                door_open = False
        elif phase == Phase.PERSON_WALK:
            t_phase += dt
            u = min(1.0, t_phase / dur_walk)
            person_x = 80 + (door_x0 - 40 - 80) * u
            if u >= 1.0:
                if needs_align:
                    phase = Phase.ALIGN_LOBBY
                else:
                    phase = Phase.OPEN_BOARD
                t_phase = 0.0
        elif phase == Phase.ALIGN_LOBBY:
            t_phase += dt
            u = min(1.0, t_phase / dur_align)
            car_display_floor = align_start + (lobby - align_start) * u
            if u >= 1.0:
                phase = Phase.OPEN_BOARD
                t_phase = 0.0
                car_display_floor = float(lobby)
        elif phase == Phase.OPEN_BOARD:
            door_open = True
            t_phase += dt
            if t_phase > 1.2:
                phase = Phase.CLOSE_LOBBY
                t_phase = 0.0
        elif phase == Phase.CLOSE_LOBBY:
            door_open = False
            t_phase += dt
            if t_phase > 0.12:
                person_in_car = True
            if t_phase >= dur_close:
                phase = Phase.RIDE_UP
                t_phase = 0.0
        elif phase == Phase.RIDE_UP:
            person_in_car = True
            t_phase += dt
            u = min(1.0, t_phase / dur_ride)
            car_display_floor = lobby + (dest_floor - lobby) * u
            if u >= 1.0:
                car_display_floor = dest_floor
                phase = Phase.OPEN_DEST
                t_phase = 0.0
        elif phase == Phase.OPEN_DEST:
            person_in_car = True
            door_open = True
            t_phase += dt
            if t_phase >= dur_dest_open:
                phase = Phase.END
                t_phase = 0.0
        elif phase == Phase.IDLE:
            pass
        elif phase == Phase.END:
            person_in_car = True
            door_open = True

        screen.fill((32, 36, 48))
        for fl in range(1, num_floors + 1):
            y = int(floor_to_y(fl))
            col = (90, 120, 140) if fl == lobby else (55, 62, 74)
            pygame.draw.line(screen, col, (shaft_left - 120, y), (shaft_left + shaft_w + 160, y), 1)
            lbl = font.render(str(fl), True, (200, 210, 220))
            screen.blit(lbl, (shaft_left - 115, y - 12))

        pygame.draw.rect(
            screen,
            (70, 74, 88),
            pygame.Rect(shaft_left, int(floor_to_y(num_floors)), shaft_w, int(floor_to_y(lobby) - floor_to_y(num_floors))),
            width=2,
        )

        cy = int(floor_to_y(car_display_floor) - car_h // 2)
        pygame.draw.rect(screen, (200, 90, 70), pygame.Rect(shaft_left + 6, cy, shaft_w - 12, car_h))

        if door_open:
            pygame.draw.rect(screen, (120, 200, 160), pygame.Rect(door_x0, cy - 4, 6, car_h + 8))
            pygame.draw.rect(screen, (120, 200, 160), pygame.Rect(door_x1 - 6, cy - 4, 6, car_h + 8))
        else:
            pygame.draw.rect(screen, (160, 170, 190), pygame.Rect(door_x0, cy - 4, 6, car_h + 8))
            pygame.draw.rect(screen, (160, 170, 190), pygame.Rect(door_x1 - 6, cy - 4, 6, car_h + 8))

        panel_x = shaft_left + shaft_w + 30
        pygame.draw.rect(screen, (45, 48, 58), pygame.Rect(panel_x, 120, 56, min(420, num_floors * 18)))
        btn_lit_phases = (
            Phase.OPEN_BOARD,
            Phase.CLOSE_LOBBY,
            Phase.RIDE_UP,
            Phase.OPEN_DEST,
            Phase.END,
        )
        for fl in range(num_floors, 0, -1):
            py = 120 + (num_floors - fl) * 18
            lit = fl == dest_highlight and phase in btn_lit_phases
            col = (255, 220, 80) if lit else (140, 145, 155)
            pygame.draw.circle(screen, col, (panel_x + 28, py + 8), 6)

        if person_in_car:
            px = int(cabin_cx)
            py = int(floor_to_y(car_display_floor) - 18)
        else:
            px = int(person_x)
            py = int(floor_to_y(lobby) - 18)
        pygame.draw.circle(screen, (240, 200, 160), (px, py), 12)

        meta = sc.get("meta", {})
        ei = meta.get("event_index", 0)
        tot = meta.get("total_events", 0)
        info_lines = [
            f"로그 #{ei} / 총 {tot}건  ({meta.get('ts_iso', '')})",
            f"Unit {ev['unit_id']}  집 층 {ev['floor']}  ({ev['kind']})",
            f"Passive: {sched['passive']}  car: {sched['chosen_car_id']}",
            f"Predicted walk (MA): {sched['predicted_walk_sec']:.1f}s  actual walk: {ev['travel_time_sec']:.1f}s",
            f"Phase: {phase.name}",
        ]
        for i, line in enumerate(info_lines):
            screen.blit(title_font.render(line, True, (230, 235, 245)), (24, 16 + i * 26))

        hint = font.render("ESC quit | SPACE skip to end", True, (160, 165, 175))
        screen.blit(hint, (24, h - 36))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
