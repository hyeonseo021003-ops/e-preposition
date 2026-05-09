"""Mock PLC: serialize schedule commands for sim / logs."""

from __future__ import annotations

from dataclasses import asdict

from e_preposition.core.models import PLCCommand
from e_preposition.core.scheduler import ScheduleResult, schedule_for_auth


def commands_to_dicts(cmds: list[PLCCommand]) -> list[dict]:
    return [asdict(c) for c in cmds]


def run_schedule(
    *args,
    **kwargs,
) -> ScheduleResult:
    return schedule_for_auth(*args, **kwargs)
