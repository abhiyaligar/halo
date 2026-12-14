"""Local, per-case summaries for detached evaluation runs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .run_state import PARALLEL_DETACH_STATE, run_artifact_root


def expected_cases(catalog: str, selected: list[str] | None = None) -> list[str]:
    """Return the ordered case IDs for a catalog or an explicit selected subset."""
    from setup_and_run import load_scenarios

    ids, _ = load_scenarios(catalog)
    if selected is None:
        return ids
    if len(selected) != len(set(selected)):
        raise ValueError("selected case list contains duplicates")
    allowed = set(ids)
    invalid = [case_id for case_id in selected if case_id not in allowed]
    if invalid:
        raise ValueError(f"selected cases are outside catalog {catalog!r}: {invalid[:5]}")
    return list(selected)


def _read_state(path: Path) -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"run state must be an object: {path}")
    return raw


def _worker_rows(state: dict[str, Any], run_root: Path) -> list[dict[str, Any]]:
    mode = str(state.get("mode") or "")
    agent_mode = str(state.get("agent_mode") or ("teacher" if mode == "3" else "baseline"))
    rows: list[dict[str, Any]] = []
    for worker in state.get("states") or []:
        worker_id = worker.get("worker_id", -1)
        sandbox_id = str(worker.get("sandbox_id") or "")
        worker_dir = run_root / f"w{int(worker_id):03d}_{sandbox_id[:8]}"
        report_path = worker_dir / f"last_suite_{agent_mode}.json"
        if report_path.is_file():
            try:
                report = json.loads(report_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                report = None
            if isinstance(report, dict) and isinstance(report.get("results"), list):
                rows.extend(row for row in report["results"] if isinstance(row, dict))
                continue
        for fault in worker.get("faults") or []:
            episode_path = worker_dir / f"episode_{fault}.json"
            if not episode_path.is_file():
                continue
            try:
                row = json.loads(episode_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(row, dict):
                row.setdefault("fault_family", fault)
                rows.append(row)
    return rows


def _row_status(row: dict[str, Any] | None) -> str:
    if row is None:
        return "incomplete"
    if row.get("skipped") or row.get("credit_exhausted"):
        return "incomplete"
    if row.get("success") is True and row.get("reward") == 1.0:
        return "passed"
    if row.get("outcome") == "startup_failed":
        return "infra"
    agent_touched = any(row.get(key) is not None for key in ("turns", "verifier", "session_id"))
    if not agent_touched:
        return "infra"
    return "failed"


def summarize_run(state_path: Path) -> dict[str, Any]:
    """Summarize a fetched run against the exact cases stored in its state file."""
    state_path = state_path.expanduser().resolve()
    state = _read_state(state_path)
    state_workers = state.get("states") or []
    worker_catalogs = [worker.get("catalog") for worker in state_workers if worker.get("catalog")]
    catalog = str(state.get("catalog") or (worker_catalogs[0] if worker_catalogs else "eval"))
    selected = state.get("expected_faults")
    if not isinstance(selected, list):
        selected = [case_id for worker in state_workers for case_id in worker.get("faults") or []]
    selected = [str(case_id) for case_id in selected]
    if not state.get("catalog") and not worker_catalogs and selected:
        for candidate in ("gym", "cascading", "frozen", "eval"):
            try:
                if all(case_id in expected_cases(candidate) for case_id in selected):
                    catalog = candidate
                    break
            except (ValueError, RuntimeError):
                continue
    selected = expected_cases(catalog, selected)
    legacy_state = state_path.name == PARALLEL_DETACH_STATE.name
    fallback_root = run_artifact_root(None if legacy_state else state_path)
    run_root = Path(state.get("artifacts_dir") or fallback_root)
    rows = _worker_rows(state, run_root)
    by_case: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        case_id = str(row.get("fault_family") or row.get("fault") or "")
        if case_id:
            by_case.setdefault(case_id, []).append(row)

    from setup_and_run import load_scenarios

    _, metadata = load_scenarios(catalog)
    cases: list[dict[str, Any]] = []
    for case_id in selected:
        matching = by_case.get(case_id, [])
        row = matching[-1] if len(matching) == 1 else None
        status = "duplicate" if len(matching) > 1 else _row_status(row)
        cases.append(
            {
                "case_id": case_id,
                "set": metadata[case_id].get("set", catalog),
                "difficulty": metadata[case_id].get("difficulty"),
                "status": status,
                "reward": row.get("reward") if row else None,
                "error": row.get("error") if row else ("duplicate case result" if matching else "missing result"),
            }
        )

    def bucket(case_set: str | None = None) -> dict[str, int]:
        group = [case for case in cases if case_set is None or case["set"] == case_set]
        return {
            "expected": len(group),
            "passed": sum(case["status"] == "passed" for case in group),
            "failed": sum(case["status"] == "failed" for case in group),
            "infra": sum(case["status"] == "infra" for case in group),
            "incomplete": sum(case["status"] in {"incomplete", "duplicate"} for case in group),
        }

    return {
        "state_file": str(state_path),
        "catalog": catalog,
        "model": state.get("model", ""),
        "expected_cases": selected,
        "results": cases,
        "unexpected_cases": sorted(set(by_case) - set(selected)),
        "overall": bucket(),
        "frozen": bucket("eval") if catalog in {"frozen", "eval"} else None,
        "cascading": bucket("cascading") if catalog in {"eval", "cascading"} else None,
    }


def summarize_state(
    state_path: Path, *, baseline_state_path: Path | None = None
) -> dict[str, Any]:
    """Summarize one run and optionally compare it with a baseline run."""
    current = summarize_run(state_path)
    if baseline_state_path is None:
        return current
    baseline = summarize_run(baseline_state_path)
    current_cases = {row["case_id"]: row for row in current["results"]}
    baseline_cases = {row["case_id"]: row for row in baseline["results"]}
    common = sorted(set(current_cases) & set(baseline_cases))
    comparable = [
        case_id
        for case_id in common
        if current_cases[case_id]["status"] in {"passed", "failed"}
        and baseline_cases[case_id]["status"] in {"passed", "failed"}
    ]
    def compare_set(case_set: str | None = None) -> dict[str, Any]:
        subset = [
            case_id
            for case_id in comparable
            if case_set is None or current_cases[case_id].get("set") == case_set
        ]
        current_passed = sum(current_cases[c]["status"] == "passed" for c in subset)
        baseline_passed = sum(baseline_cases[c]["status"] == "passed" for c in subset)
        gained = [
            case_id
            for case_id in subset
            if current_cases[case_id]["status"] == "passed"
            and baseline_cases[case_id]["status"] == "failed"
        ]
        lost = [
            case_id
            for case_id in subset
            if current_cases[case_id]["status"] == "failed"
            and baseline_cases[case_id]["status"] == "passed"
        ]
        return {
            "comparable": len(subset),
            "current_passed": current_passed,
            "baseline_passed": baseline_passed,
            "passed_delta": current_passed - baseline_passed,
            "gained": len(gained),
            "gained_cases": gained,
            "lost": len(lost),
            "lost_cases": lost,
        }

    current["baseline"] = baseline
    current["comparison"] = {
        "common_expected": len(common),
        "comparable": len(comparable),
        "not_comparable": len(common) - len(comparable),
        "overall": compare_set(),
        "frozen": compare_set("eval"),
        "cascading": compare_set("cascading"),
    }
    return current
