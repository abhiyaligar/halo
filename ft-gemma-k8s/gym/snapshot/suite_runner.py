#!/usr/bin/env python3
"""In-sandbox suite orchestrator — keeps running if the laptop host disconnects.

Runs fault inject + sandbox_agent for each scenario, always with reveal_fault=false.
Writes progress under /tmp/halo_suite/.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import fault_generator as fg
import sandbox_agent as agent

SUITE_DIR = Path(os.environ.get("HALO_SUITE_DIR", "/tmp/halo_suite"))
PROGRESS_PATH = SUITE_DIR / "progress.jsonl"
REPORT_PATH = SUITE_DIR / "report.json"
STATUS_PATH = SUITE_DIR / "status.json"
ACTIVE_EPISODE_PATH = SUITE_DIR / "active_episode.json"
LOG_PATH = SUITE_DIR / "suite.log"
MAX_AGENT_TIMEOUT_SECONDS = 6 * 60 * 60


def _log(msg: str) -> None:
    line = f"[{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}] {msg}"
    print(line, flush=True)
    SUITE_DIR.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def _write_status(**fields: Any) -> None:
    SUITE_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"updated_at": time.time(), **fields}
    STATUS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _classify_outcome(row: dict[str, Any]) -> str:
    """Return passed | failed | startup_failed for dashboard counters."""
    if row.get("success"):
        return "passed"
    # Agent never started / inject-bootstrap blew up (no turns/verifier/session).
    agent_touched = any(k in row for k in ("turns", "verifier", "session_id"))
    if not agent_touched and not row.get("skipped"):
        return "startup_failed"
    return "failed"


def _counter_fields(results: list[dict[str, Any]], *, total: int) -> dict[str, Any]:
    passed = sum(1 for r in results if _classify_outcome(r) == "passed")
    startup_failed = sum(1 for r in results if _classify_outcome(r) == "startup_failed")
    failed = sum(1 for r in results if _classify_outcome(r) == "failed")
    return {
        "passed": passed,
        "failed": failed,
        "startup_failed": startup_failed,
        "completed": len(results),
        "total": total,
        "added": total,
    }


def _run_fault_local(fault: str) -> str:
    """Reset/apply/wait/inject in-process (no Daytona proxy). Returns deployment UID.

    Always re-applies the prod-app baseline before inject — start_k8s.sh alone
    only brings the node up, not the web-api Deployment/Service.

    Hard-checks that the inject actually breaks pod health and HTTP hosting
    before the agent is allowed to start.
    """
    # Namespace deletion cannot undo a cordon left by a previous episode.
    nodes = json.loads(fg.kubectl("get", "nodes", "-o", "json").stdout)["items"]
    for node in nodes:
        if node.get("spec", {}).get("unschedulable"):
            fg.kubectl("uncordon", node["metadata"]["name"])
    fg.reset_namespace()
    fg.apply_yaml(fg.baseline_manifest())
    fg.wait_for_ready(timeout_s=180)
    uid = fg.deployment_uid()
    if not uid:
        raise RuntimeError(f"baseline applied but deployment UID missing for {fault}")
    inject = fg.SCENARIOS[fault]["inject"]
    inject()
    from faults.utils.baseline import assert_inject_broken

    assert_inject_broken(scenario_id=fault)
    return uid


def _agent_timeout_seconds() -> float:
    """Give the agent its episode budget plus a cleanup/final-verifier margin."""
    explicit = os.environ.get("HALO_AGENT_TIMEOUT_SECONDS")
    if explicit:
        try:
            timeout_s = float(explicit)
            if math.isfinite(timeout_s):
                return min(MAX_AGENT_TIMEOUT_SECONDS, max(1.0, timeout_s))
        except ValueError:
            pass
    try:
        wall_seconds = float(os.environ.get("HALO_EPISODE_WALL_SECONDS", "4800"))
        if not math.isfinite(wall_seconds):
            wall_seconds = 4800.0
    except ValueError:
        wall_seconds = 4800.0
    return min(MAX_AGENT_TIMEOUT_SECONDS, max(60.0, wall_seconds + 300.0))


def _output_text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _terminate_agent_process_group(proc: subprocess.Popen[str]) -> tuple[str, str]:
    """Stop the agent and any kubectl child it may have left running."""
    try:
        if os.name == "posix":
            os.killpg(proc.pid, signal.SIGTERM)
        else:
            proc.terminate()
    except (OSError, ProcessLookupError):
        pass
    try:
        stdout, stderr = proc.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            if os.name == "posix":
                os.killpg(proc.pid, signal.SIGKILL)
            else:
                proc.kill()
        except (OSError, ProcessLookupError):
            pass
        stdout, stderr = proc.communicate()
    return _output_text(stdout), _output_text(stderr)


def _run_agent(
    *,
    fault: str,
    uid: str,
    difficulty: str,
    agent_mode: str,
) -> dict[str, Any]:
    env = os.environ.copy()
    cmd = [
        sys.executable,
        str(Path(__file__).resolve().parent / "sandbox_agent.py"),
        "--fault-family",
        fault,
        "--deployment-uid",
        uid,
        "--difficulty",
        difficulty,
        "--reveal-fault",
        "false",
        "--summary",
        "",
        "--mode",
        agent_mode,
        "--progress-path",
        str(ACTIVE_EPISODE_PATH),
    ]
    timeout_s = _agent_timeout_seconds()
    proc = subprocess.Popen(
        cmd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        start_new_session=(os.name == "posix"),
    )
    timed_out = False
    try:
        stdout, stderr = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        stdout, stderr = _terminate_agent_process_group(proc)

    out = _output_text(stdout) + "\n" + _output_text(stderr)
    for line in out.splitlines():
        if line.startswith("HALO_AGENT_RESULT="):
            return json.loads(line[len("HALO_AGENT_RESULT=") :])
    if timed_out:
        turns = sum(1 for line in out.splitlines() if line.startswith("HALO_AGENT_TURN="))
        session_match = re.search(r"(?m)^HALO_WC_EPISODE=(\S+)", out)
        tail = out[-2000:]
        return {
            "success": False,
            "reward": 0.0,
            "turns": turns,
            "session_id": session_match.group(1) if session_match else None,
            "verifier": {
                "success": False,
                "reward": 0.0,
                "note": "agent subprocess exceeded its wall-clock timeout",
            },
            "timeout": True,
            "error": f"agent subprocess timed out after {timeout_s:g}s. Tail:\n{tail}",
        }
    raise RuntimeError(
        f"agent produced no HALO_AGENT_RESULT for {fault} (exit={proc.returncode}). "
        f"Tail:\n{out[-2000:]}"
    )
def run_suite(*, faults: list[str], agent_mode: str) -> dict[str, Any]:
    SUITE_DIR.mkdir(parents=True, exist_ok=True)
    if PROGRESS_PATH.exists():
        PROGRESS_PATH.unlink()
    results: list[dict[str, Any]] = []
    total = len(faults)
    _write_status(
        state="running",
        current=None,
        **_counter_fields(results, total=total),
    )
    _log(f"suite start mode={agent_mode} episodes={total} reveal=false")

    stopped_credits = False
    skipped: list[str] = []
    kubeconfig = Path(config_path) if (config_path := os.environ.get("KUBECONFIG")) else None
    original_config = kubeconfig.read_bytes() if kubeconfig is not None else None

    for idx, fault in enumerate(faults, start=1):
        ACTIVE_EPISODE_PATH.unlink(missing_ok=True)
        if stopped_credits:
            skipped.append(fault)
            row = {
                "fault_family": fault,
                "difficulty": fg.SCENARIOS[fault]["difficulty"],
                "reveal_fault": False,
                "success": False,
                "reward": 0.0,
                "error": "skipped: LLM credits/quota exhausted earlier in suite",
                "credit_exhausted": True,
                "skipped": True,
                "outcome": "failed",
            }
            results.append(row)
            with PROGRESS_PATH.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            _write_status(
                state="running",
                current=None,
                **_counter_fields(results, total=total),
            )
            continue

        difficulty = fg.SCENARIOS[fault]["difficulty"]
        _write_status(
            state="running",
            current=fault,
            difficulty=difficulty,
            **_counter_fields(results, total=total),
        )
        _log(f"=== [{idx}/{len(faults)}] {fault} ({difficulty}) ===")
        row: dict[str, Any] = {
            "fault_family": fault,
            "difficulty": difficulty,
            "reveal_fault": False,
        }
        try:
            # Restore the worker's original API endpoint after any agent config edits.
            if kubeconfig is not None and original_config is not None and (
                not kubeconfig.exists() or kubeconfig.read_bytes() != original_config
            ):
                kubeconfig.write_bytes(original_config)
            uid = _run_fault_local(fault)
            _log(f"injected {fault}; uid={uid}")
            payload = _run_agent(
                fault=fault,
                uid=uid,
                difficulty=difficulty,
                agent_mode=agent_mode,
            )
            row.update(
                {
                    "success": bool(payload.get("success")),
                    "reward": payload.get("reward"),
                    "turns": payload.get("turns"),
                    "session_id": payload.get("session_id"),
                    "error": payload.get("error"),
                    "verifier": payload.get("verifier"),
                    "credit_exhausted": bool(payload.get("credit_exhausted")),
                }
            )
            episode_path = SUITE_DIR / f"episode_{fault}.json"
            episode_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            _log(
                f"done {fault}: success={row['success']} reward={row.get('reward')} "
                f"turns={row.get('turns')}"
            )
            if row.get("credit_exhausted") or (
                isinstance(row.get("error"), str)
                and "credit" in row["error"].lower()
                and ("quota" in row["error"].lower() or "exhaust" in row["error"].lower())
            ):
                stopped_credits = True
                _log(f"CREDIT EXHAUSTED after {fault} — skipping remaining faults")
                print("HALO_CREDIT_EXHAUSTED=1", flush=True)
        except Exception as exc:  # noqa: BLE001 — continue remaining scenarios unless credits
            err = str(exc)
            row.update({"success": False, "reward": 0.0, "error": err})
            _log(f"FAILED {fault}: {exc}")
            low = err.lower()
            if any(
                n in low
                for n in (
                    "insufficient_quota",
                    "insufficient_funds",
                    "credit",
                    "quota exceeded",
                    "billing",
                    "payment required",
                )
            ) and any(n in low for n in ("quota", "credit", "billing", "balance", "fund", "exhaust")):
                row["credit_exhausted"] = True
                stopped_credits = True
                _log(f"CREDIT EXHAUSTED after {fault} — skipping remaining faults")
                print("HALO_CREDIT_EXHAUSTED=1", flush=True)
        row["outcome"] = _classify_outcome(row)
        results.append(row)
        with PROGRESS_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        _write_status(
            state="running",
            current=None,
            **_counter_fields(results, total=total),
        )

    counters = _counter_fields(results, total=total)
    passed = counters["passed"]
    report = {
        "mode": agent_mode,
        "reveal_fault": False,
        "episodes": len(results),
        "passed": passed,
        "failed": counters["failed"],
        "startup_failed": counters["startup_failed"],
        "credit_exhausted": stopped_credits,
        "skipped_after_credits": skipped,
        "results": results,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    final_state = "stopped_credits" if stopped_credits else "done"
    _write_status(
        state=final_state,
        current=None,
        report=str(REPORT_PATH),
        credit_exhausted=stopped_credits,
        **counters,
    )
    _log(
        f"suite complete state={final_state} "
        f"passed={passed} failed={counters['failed']} "
        f"startup_failed={counters['startup_failed']} "
        f"done={counters['completed']}/{total} report={REPORT_PATH}"
    )
    print(f"HALO_SUITE_RESULT={json.dumps(report)}", flush=True)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--faults",
        default="",
        help="comma-separated scenario ids (default: full catalog order)",
    )
    parser.add_argument("--mode", choices=("baseline", "teacher"), default="baseline")
    args = parser.parse_args(argv)
    if args.faults.strip():
        faults = [f.strip() for f in args.faults.split(",") if f.strip()]
    else:
        faults = list(fg.scenario_ids())
    unknown = [f for f in faults if f not in fg.SCENARIOS]
    if unknown:
        raise SystemExit(f"unknown scenarios: {', '.join(unknown)}")
    # Keep import of agent module for path/side-effect sanity; episode runs via subprocess.
    _ = agent.MAX_STEPS
    run_suite(faults=faults, agent_mode=args.mode)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
