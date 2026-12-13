"""Paths, persistence, and coverage summaries for detached run manifests."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

GYM_DIR = Path(__file__).resolve().parents[1]
DETACH_STATE = GYM_DIR / "last_detach.json"
PARALLEL_DETACH_STATE = GYM_DIR / "last_parallel_detach.json"
PROVIDER_ROUTES_STATE = GYM_DIR / "last_provider_routes.json"
FETCH_ROOT = GYM_DIR / "detached_parallel"


def run_artifact_root(state_path: Path | None) -> Path:
    """Return an artifact directory uniquely scoped to the selected run state."""
    if state_path is None:
        return FETCH_ROOT
    return state_path.parent / f"{state_path.stem}-artifacts"


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    """Replace a JSON state file atomically so pollers never see partial data."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(
        f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
    )
    try:
        temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def load_parallel_detach_states(
    path: Path | None = None, *, allow_empty: bool = False
) -> list[dict[str, Any]]:
    """Collect sandbox states from parallel / multi-route detach JSON files."""
    states: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _add(items: list[dict[str, Any]]) -> None:
        for st in items:
            sid = str(st.get("sandbox_id") or "")
            if not sid or sid in seen:
                continue
            seen.add(sid)
            states.append(st)

    candidates: list[Path] = []
    if path is not None:
        candidates.append(path)
    else:
        candidates.extend(
            [
                PARALLEL_DETACH_STATE,
                PROVIDER_ROUTES_STATE,
                DETACH_STATE,  # single-sandbox --pilot / --detach
            ]
        )

    for p in candidates:
        if not p.is_file():
            continue
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            # last_provider_routes.json: list of multi-state blobs
            for blob in raw:
                if isinstance(blob, dict) and "states" in blob:
                    _add(list(blob.get("states") or []))
                elif isinstance(blob, dict) and blob.get("sandbox_id"):
                    _add([blob])
        elif isinstance(raw, dict):
            if "states" in raw:
                _add(list(raw.get("states") or []))
            elif raw.get("sandbox_id"):
                _add([raw])

    if not states and allow_empty and path is not None and path.is_file():
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and isinstance(raw.get("states"), list):
            return []
    if not states:
        raise SystemExit(
            f"No detach state found. Expected {PARALLEL_DETACH_STATE.name}, "
            f"{PROVIDER_ROUTES_STATE.name}, or {DETACH_STATE.name} after --detach/--pilot/--smoke."
        )
    return states


def summarize_parallel_progress(
    manifest: dict[str, Any],
    worker_states: list[dict[str, Any]],
    worker_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Summarize selected cases and terminal worker readiness without I/O."""
    expected = manifest.get("expected_faults")
    if not isinstance(expected, list):
        expected = [fault for state in worker_states for fault in state.get("faults") or []]
    expected_cases = [str(fault) for fault in expected]
    assigned = [str(fault) for state in worker_states for fault in state.get("faults") or []]
    assigned_set = set(assigned)
    expected_set = set(expected_cases)
    counts: dict[str, int] = {}
    for case in assigned:
        counts[case] = counts.get(case, 0) + 1
    duplicates = sorted(case for case, count in counts.items() if count > 1)
    ready_workers = sum(
        bool(row.get("report_ready"))
        and not row.get("running")
        and row.get("phase") not in {"running", "unknown", "error", "gone"}
        for row in worker_rows
    )
    shard_firsts = manifest.get("shard_first_faults")
    expected_workers = len(shard_firsts) if isinstance(shard_firsts, list) else len(worker_states)
    return {
        "expected_workers": expected_workers,
        "launched_workers": len(worker_states),
        "ready_workers": ready_workers,
        "expected_cases": len(expected_cases),
        "assigned_cases": len(assigned_set),
        "duplicate_cases": duplicates,
        "unassigned_cases": sorted(expected_set - assigned_set),
        "unexpected_cases": sorted(assigned_set - expected_set),
        "shards_disjoint": not duplicates and not (assigned_set - expected_set),
        "coverage_complete": (
            not duplicates
            and expected_set == assigned_set
            and len(assigned) == len(expected_cases)
        ),
    }
