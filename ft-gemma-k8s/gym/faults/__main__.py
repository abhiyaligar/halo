"""python -m faults [--list] [scenario_id] ..."""

from __future__ import annotations

import sys

from faults.cli import main

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001 — CLI entrypoint
        print(f"[fault_generator] ERROR: {exc}", file=sys.stderr, flush=True)
        raise SystemExit(1) from exc
