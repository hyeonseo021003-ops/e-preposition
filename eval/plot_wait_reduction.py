"""
Compare baseline vs pre-positioning lobby wait (synthetic log).

Run from repo root:
  PYTHONPATH=. python -m e_preposition.eval.plot_wait_reduction
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt

from e_preposition.core.models import BuildingConfig
from e_preposition.eval.metrics import wait_pair_for_event
from e_preposition.io import load_auth_events, load_elevator_snapshots


def build_history_before(events: list, index: int) -> dict[str, list[float]]:
    h: dict[str, list[float]] = {}
    for ev in events[:index]:
        h.setdefault(ev.auth_id, []).append(ev.travel_time_sec)
    return h


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "data",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "data" / "wait_comparison.png",
    )
    args = parser.parse_args()
    auth_path = args.data_dir / "auth_week.jsonl"
    snap_path = args.data_dir / "elevator_snapshots.jsonl"
    events = load_auth_events(auth_path)
    snaps = load_elevator_snapshots(snap_path)
    building = BuildingConfig()

    bases: list[float] = []
    pres: list[float] = []
    for i, ev in enumerate(events):
        past = events[:i]
        hist = build_history_before(events, i)
        row = snaps[i] if i < len(snaps) else snaps[-1]
        pair = wait_pair_for_event(ev, past, row, hist, building)
        bases.append(pair.baseline_wait_sec)
        pres.append(pair.pre_wait_sec)

    mean_b = sum(bases) / len(bases) if bases else 0.0
    mean_p = sum(pres) / len(pres) if pres else 0.0
    reduction_pct = 100.0 * (1.0 - mean_p / mean_b) if mean_b > 1e-6 else 0.0

    fig, ax = plt.subplots(figsize=(8, 4))
    ver_parts = [int(x) for x in mpl.__version__.split(".")[:2]]
    box_kw: dict = {}
    if ver_parts[0] > 3 or (ver_parts[0] == 3 and ver_parts[1] >= 9):
        box_kw["tick_labels"] = ["Baseline", "Pre-position"]
    else:
        box_kw["labels"] = ["Baseline", "Pre-position"]
    ax.boxplot([bases, pres], **box_kw)
    ax.set_ylabel("Lobby wait (s)")
    ax.set_title(
        f"Lobby wait: baseline vs pre-position (mean reduction {reduction_pct:.1f}%)",
    )
    fig.tight_layout()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out, dpi=150)
    print(f"Mean baseline {mean_b:.2f}s, mean pre {mean_p:.2f}s, reduction {reduction_pct:.1f}%")
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
