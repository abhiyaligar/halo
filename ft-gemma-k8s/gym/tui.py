#!/usr/bin/env python3
"""Simple interactive TUI for Halo gym (stdlib only).

Run from gym/ or repo root:
  python tui.py
  python setup_and_run.py --tui
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable


def clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def pause(msg: str = "Press Enter…") -> None:
    try:
        input(msg)
    except EOFError:
        pass


def run_cmd(args: list[str], *, cwd: Path = ROOT) -> int:
    print()
    print(">", " ".join(args))
    print("-" * 60)
    proc = subprocess.run([PY, *args], cwd=str(cwd))
    print("-" * 60)
    print(f"exit={proc.returncode}")
    return int(proc.returncode)


def header(snap_line: str = "") -> None:
    clear()
    print("=" * 56)
    print("  Halo Gym  —  simple control panel")
    print("=" * 56)
    if snap_line:
        print(snap_line)
        print("-" * 56)


def status_line() -> str:
    try:
        import observe

        snap = observe.collect_snapshot(live=False)
        det = snap.get("detach") or {}
        sft = snap.get("sft") or {}
        rem = snap.get("budget_remaining_usd") or {}
        smoke = snap.get("smoke") or {}
        eps = snap.get("episode_counters") or {}
        smoke_s = (
            f"smoke {smoke.get('passed')}/{ (smoke.get('passed') or 0) + (smoke.get('failed') or 0) }"
            if smoke.get("passed") is not None
            else "smoke -"
        )
        return (
            f"  sandboxes={det.get('sandbox_count', 0)}  "
            f"sft={sft.get('lines', 0)}  "
            f"P/F/S {eps.get('passed', 0)}/{eps.get('failed', 0)}/{eps.get('startup_failed', 0)} "
            f"done {eps.get('completed', 0)}/{eps.get('total', 0)}  "
            f"{smoke_s}  "
            f"OpenAI≈${rem.get('openai')}  Mistral≈${rem.get('mistral')}"
        )
    except Exception as exc:  # noqa: BLE001
        return f"  (status unavailable: {exc})"


def menu() -> str:
    header(status_line())
    print(
        """
  1) Status dashboard
  2) Live status (probe sandboxes)
  3) Smoke  — OpenAI + Mistral Ready/HTTP200
  4) Pilot  — 5 hard OpenAI (detach)
  5) Pilot  — 5 hard Mistral (detach)
  6) EXTRA300 SPLIT — g101–400 overnight
      OpenAI 150 hard + Mistral 150 mid; 30 boxes × 10 unique faults
  7) Fetch all  (keep sandboxes)
  8) Fetch all  + delete sandboxes
  9) Watch status every 15s  (Ctrl+C to stop)

  0) Quit
"""
    )
    try:
        return (input("  Choose [0-9]: ") or "").strip()
    except (EOFError, KeyboardInterrupt):
        return "0"


def main() -> int:
    actions = {
        "1": ["observe.py"],
        "2": ["observe.py", "--live"],
        "3": ["setup_and_run.py", "--smoke", "--yes"],
        "4": ["setup_and_run.py", "--pilot", "--pilot-count", "5", "--openai", "--yes"],
        "5": ["setup_and_run.py", "--pilot", "--pilot-count", "5", "--mistral", "--yes"],
        "6": [
            "setup_and_run.py",
            "--extra300-split",
            "--yes",
            "--parallel-sandboxes",
            "30",
        ],
        "7": ["setup_and_run.py", "--yes", "--fetch-parallel"],
        "8": ["setup_and_run.py", "--yes", "--fetch-parallel", "--delete-sandbox"],
        "9": ["observe.py", "--watch", "15"],
    }

    while True:
        choice = menu()
        if choice in {"0", "q", "Q"}:
            clear()
            print("Bye.")
            return 0
        if choice not in actions:
            print("  Invalid choice.")
            pause()
            continue
        try:
            run_cmd(actions[choice])
        except KeyboardInterrupt:
            print("\n(interrupted)")
        pause()


if __name__ == "__main__":
    raise SystemExit(main())
