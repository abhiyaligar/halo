"""Worker artifact backup, validation, and filesystem coordination."""

from __future__ import annotations

import json
import os
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

ARTIFACT_LOCKS_LOCK = threading.Lock()
ARTIFACT_LOCKS: dict[str, threading.Lock] = {}


def artifact_lock(path: Path) -> threading.Lock:
    key = str(path.resolve())
    with ARTIFACT_LOCKS_LOCK:
        return ARTIFACT_LOCKS.setdefault(key, threading.Lock())


def _parse_json_artifact(data: bytes | str) -> dict | None:
    try:
        raw = data.decode("utf-8", errors="strict") if isinstance(data, bytes) else data
        payload = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def _atomic_artifact_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _read_json_artifact(path: Path) -> dict | None:
    try:
        return _parse_json_artifact(path.read_bytes())
    except OSError:
        return None


def _valid_episode_artifact(payload: dict | None, fault: str) -> bool:
    return bool(
        payload
        and payload.get("fault_family") == fault
        and isinstance(payload.get("success"), bool)
        and isinstance(payload.get("turns"), int)
        and isinstance(payload.get("trajectory"), list)
        and isinstance(payload.get("turn_records"), list)
    )


def _valid_report_artifact(payload: dict | None, faults: list[str]) -> bool:
    if not payload or not isinstance(payload.get("results"), list):
        return False
    rows = [row for row in payload["results"] if isinstance(row, dict)]
    ids = [str(row.get("fault_family") or row.get("fault") or "") for row in rows]
    return len(rows) == len(faults) and len(set(ids)) == len(ids) and set(ids) == set(faults)


def _active_artifact_is_newer(
    candidate: dict,
    existing: dict | None,
    faults: list[str],
) -> bool:
    fault = str(candidate.get("fault_family") or "")
    if fault not in faults:
        return False
    turn = candidate.get("turn")
    updated_at = candidate.get("updated_at")
    recent = candidate.get("recent_messages")
    if not isinstance(turn, int) or turn < 0 or not isinstance(updated_at, (int, float)):
        return False
    if not isinstance(recent, list):
        return False
    if existing is None:
        return True
    old_fault = str(existing.get("fault_family") or "")
    old_turn = existing.get("turn")
    old_updated = existing.get("updated_at")
    if old_fault not in faults or not isinstance(old_turn, int) or not isinstance(old_updated, (int, float)):
        return True
    candidate_order = (faults.index(fault), turn, float(updated_at))
    existing_order = (faults.index(old_fault), old_turn, float(old_updated))
    return candidate_order > existing_order


def verify_worker_download(state: dict[str, Any], out_dir: Path) -> tuple[bool, str]:
    """Require a final report and every episode payload emitted by the worker."""
    expected = [str(fault) for fault in state.get("faults") or []]
    if not expected or len(expected) != len(set(expected)):
        return False, "worker state has no unique expected case list"
    mode = str(state.get("mode") or "")
    agent_mode = str(state.get("agent_mode") or ("teacher" if mode == "3" else "baseline"))
    report_path = out_dir / f"last_suite_{agent_mode}.json"
    if not report_path.is_file():
        return False, "final suite report was not downloaded"
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, f"final suite report is unreadable: {exc}"
    if not isinstance(report, dict) or not isinstance(report.get("results"), list):
        return False, "final suite report has no results list"
    result_rows = [row for row in report["results"] if isinstance(row, dict)]
    by_case: dict[str, list[dict[str, Any]]] = {}
    for row in result_rows:
        case_id = str(row.get("fault_family") or row.get("fault") or "")
        if case_id:
            by_case.setdefault(case_id, []).append(row)
    if set(by_case) != set(expected):
        missing = sorted(set(expected) - set(by_case))
        extra = sorted(set(by_case) - set(expected))
        return False, f"report case set mismatch (missing={missing[:4]}, extra={extra[:4]})"
    duplicates = [case_id for case_id in expected if len(by_case[case_id]) != 1]
    if duplicates:
        return False, f"report has duplicate case rows: {duplicates[:4]}"
    for case_id in expected:
        row = by_case[case_id][0]
        agent_touched = any(key in row for key in ("turns", "verifier", "session_id"))
        if not agent_touched:
            continue
        episode_path = out_dir / f"episode_{case_id}.json"
        if not episode_path.is_file():
            return False, f"episode payload was not downloaded for {case_id}"
        try:
            payload = json.loads(episode_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return False, f"episode payload is unreadable for {case_id}: {exc}"
        if not isinstance(payload, dict) or payload.get("fault_family") != case_id:
            return False, f"episode payload does not match {case_id}"
    return True, "final report and all emitted episode payloads are present"


def backup_counts(*, errors: int = 0) -> dict[str, Any]:
    return {
        "episodes_added": 0,
        "active_updated": False,
        "report_updated": False,
        "errors": errors,
    }


def backup_worker_artifacts(
    sandbox,
    *,
    faults: list[str],
    agent_mode: str,
    out_dir: Path,
    execute: Callable[..., tuple[int, str, str]],
) -> dict[str, Any]:
    """Back up finished episodes and bounded active progress from one worker."""
    result = backup_counts()
    try:
        code, listing, _ = execute(
            sandbox,
            "find /tmp/halo_suite -maxdepth 1 -type f "
            "\\( -name 'episode_*.json' -o -name 'active_episode.json' -o -name 'report.json' \\) "
            "-printf '%f\\n' 2>/dev/null",
            timeout=60,
        )
        if code != 0:
            result["errors"] += 1
            return result
        available = set((listing or "").split())

        for fault in faults:
            name = f"episode_{fault}.json"
            if name not in available:
                continue
            local = out_dir / name
            if _valid_episode_artifact(_read_json_artifact(local), fault):
                continue
            try:
                data = sandbox.fs.download_file(f"/tmp/halo_suite/{name}")
                payload = _parse_json_artifact(data)
                if not _valid_episode_artifact(payload, fault):
                    result["errors"] += 1
                    continue
                raw = data if isinstance(data, bytes) else str(data).encode("utf-8")
                _atomic_artifact_write(local, raw)
                result["episodes_added"] += 1
            except Exception:  # noqa: BLE001 — a disappearing or partial file is retried next poll
                result["errors"] += 1

        report_name = "report.json"
        if report_name in available and not _valid_report_artifact(
            _read_json_artifact(out_dir / f"last_suite_{agent_mode}.json"), faults
        ):
            report_path = out_dir / f"last_suite_{agent_mode}.json"
            try:
                data = sandbox.fs.download_file(f"/tmp/halo_suite/{report_name}")
                payload = _parse_json_artifact(data)
                if _valid_report_artifact(payload, faults):
                    old = _read_json_artifact(report_path)
                    if not _valid_report_artifact(old, faults):
                        raw = data if isinstance(data, bytes) else str(data).encode("utf-8")
                        _atomic_artifact_write(report_path, raw)
                        result["report_updated"] = True
            except Exception:  # noqa: BLE001 — preserve the last known-good report
                result["errors"] += 1

        active_name = "active_episode.json"
        if active_name in available:
            try:
                data = sandbox.fs.download_file(f"/tmp/halo_suite/{active_name}")
                raw = data if isinstance(data, bytes) else str(data).encode("utf-8")
                if len(raw) <= 64 * 1024:
                    payload = _parse_json_artifact(raw)
                    if _active_artifact_is_newer(
                        payload or {},
                        _read_json_artifact(out_dir / active_name),
                        faults,
                    ):
                        _atomic_artifact_write(out_dir / active_name, raw)
                        result["active_updated"] = True
            except Exception:  # noqa: BLE001 — preserve prior progress on a missing/partial file
                result["errors"] += 1
    except Exception:  # noqa: BLE001 — status polling should survive backup failures
        result["errors"] += 1
    return result
