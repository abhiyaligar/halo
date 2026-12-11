#!/usr/bin/env python3
"""Interactive host orchestrator for Daytona k8s-halo snapshot build and sandbox runs."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

from dotenv import dotenv_values, set_key

ROOT = Path(__file__).resolve().parent  # .../ft-gemma-k8s/gym
PROJECT = ROOT.parent  # .../ft-gemma-k8s
SNAPSHOT_DIR = ROOT / "snapshot"
ENV_PATH = ROOT / ".env"
SFT_TRACES = PROJECT / "sft" / "sft_traces.jsonl"
STOP_FILE = ROOT / "STOP"
DETACH_STATE = ROOT / "last_detach.json"
SNAPSHOT_NAME = "k8s-halo-base"

DEFAULT_MODEL = "google/gemma-3-12b-it"
DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DIFFICULTY_ORDER = ("easy", "mid", "hard", "insane")


def load_scenarios() -> tuple[list[str], dict[str, dict]]:
    """Import frozen eval catalog from gym/faults/eval/."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from faults import SCENARIOS as _SCENARIOS
    from faults import difficulty_counts, scenario_ids

    ids = list(scenario_ids(catalog="eval"))
    meta = {
        sid: {
            "difficulty": _SCENARIOS[sid]["difficulty"],
            "summary": _SCENARIOS[sid]["summary"],
            "reveal_fault": False,
            "set": _SCENARIOS[sid].get("set", "eval"),
        }
        for sid in ids
    }
    counts = difficulty_counts(catalog="eval")
    if counts.get("easy") != 5 or counts.get("mid") != 10 or counts.get("hard") != 10 or counts.get("insane") != 5:
        raise RuntimeError(f"eval distribution must be 5/10/10/5, got {counts}")
    if len(ids) != 30:
        raise RuntimeError(f"expected 30 eval scenarios, got {len(ids)}")
    return ids, meta


FAULT_FAMILIES, SCENARIO_META = load_scenarios()


def load_agent_max_steps() -> int:
    """Read MAX_STEPS from sandbox_agent.py so host poll budget matches the agent."""
    text = (SNAPSHOT_DIR / "sandbox_agent.py").read_text(encoding="utf-8")
    match = re.search(r"^MAX_STEPS\s*=\s*(\d+)\s*$", text, re.MULTILINE)
    if not match:
        return 250
    return int(match.group(1))


MAX_STEPS = load_agent_max_steps()
# Wall clock per episode (seconds). Step budget is MAX_STEPS; this stops hung LLM calls.
EPISODE_WALL_SECONDS = min(MAX_STEPS * 40, 40 * 60)
AGENT_POLL_SECONDS = EPISODE_WALL_SECONDS + 5 * 60

ENV_KEYS = (
    "MODEL_NAME",
    "API_BASE_URL",
    "DAYTONA_API_KEY",
    "OPENROUTER_API_KEY",
    "WHITECIRCLE_API_KEY",
    "WHITECIRCLE_ENVIRONMENT_ID",
    "WHITECIRCLE_REGION",
)


def _mask(value: str) -> str:
    if not value:
        return "(empty)"
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}...{value[-4:]}"


def _prompt(label: str, default: str = "", *, secret: bool = False) -> str:
    if default:
        shown = _mask(default) if secret else default
        suffix = f" [{shown}]"
    else:
        suffix = ""
    raw = input(f"{label}{suffix}: ").strip()
    return raw if raw else default


def _confirm_override(key: str, current: str, *, secret: bool = False) -> str:
    shown = _mask(current) if secret else current
    ans = input(f"{key} is set to {shown}. Keep it? [Y/n]: ").strip().lower()
    if ans in ("", "y", "yes"):
        return current
    return _prompt(f"New {key}", "", secret=secret)


def load_or_prompt_env() -> dict[str, str]:
    existing = {k: v for k, v in dotenv_values(ENV_PATH).items() if v} if ENV_PATH.exists() else {}
    # Migrate an older Baseten key if present.
    if "OPENROUTER_API_KEY" not in existing and existing.get("BASETEN_API_KEY"):
        existing["OPENROUTER_API_KEY"] = existing["BASETEN_API_KEY"]
    if existing.get("API_BASE_URL", "").startswith("https://inference.baseten.co"):
        existing["API_BASE_URL"] = DEFAULT_BASE_URL
    values: dict[str, str] = {}

    print("\n=== Model configuration ===")
    model = existing.get("MODEL_NAME", DEFAULT_MODEL)
    base = existing.get("API_BASE_URL", DEFAULT_BASE_URL)
    if "MODEL_NAME" in existing:
        values["MODEL_NAME"] = _confirm_override("MODEL_NAME", model)
    else:
        values["MODEL_NAME"] = _prompt("Target Model ID", DEFAULT_MODEL)
    if "API_BASE_URL" in existing:
        values["API_BASE_URL"] = _confirm_override("API_BASE_URL", base)
    else:
        values["API_BASE_URL"] = _prompt("Inference Base URL", DEFAULT_BASE_URL)

    print("\n=== Required API keys ===")
    for key, secret in (
        ("DAYTONA_API_KEY", True),
        ("OPENROUTER_API_KEY", True),
        ("WHITECIRCLE_API_KEY", True),
    ):
        if key in existing and existing[key]:
            values[key] = _confirm_override(key, existing[key], secret=True)
        else:
            values[key] = _prompt(key, "", secret=True)
        if not values[key]:
            raise SystemExit(f"{key} is required")

    print("\n=== White Circle environment (Events API) ===")
    env_id = existing.get("WHITECIRCLE_ENVIRONMENT_ID", "")
    if env_id:
        values["WHITECIRCLE_ENVIRONMENT_ID"] = _confirm_override("WHITECIRCLE_ENVIRONMENT_ID", env_id)
    else:
        values["WHITECIRCLE_ENVIRONMENT_ID"] = _prompt(
            "WHITECIRCLE_ENVIRONMENT_ID (required for WC event logging)",
            "",
        )
    if not values["WHITECIRCLE_ENVIRONMENT_ID"]:
        raise SystemExit("WHITECIRCLE_ENVIRONMENT_ID is required for White Circle logging")

    region = existing.get("WHITECIRCLE_REGION", "us")
    if "WHITECIRCLE_REGION" in existing:
        values["WHITECIRCLE_REGION"] = _confirm_override("WHITECIRCLE_REGION", region)
    else:
        values["WHITECIRCLE_REGION"] = _prompt("WHITECIRCLE_REGION", "us") or "us"

    ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not ENV_PATH.exists():
        ENV_PATH.write_text("", encoding="utf-8")
    for key, value in values.items():
        set_key(str(ENV_PATH), key, value)
        os.environ[key] = value

    print(f"\nSaved credentials to {ENV_PATH} (gitignored via repo .env rules / local ignore).")
    return values


def choose_mode() -> str:
    print(
        "\n=== Run mode ===\n"
        "  1: Build/Rebuild Daytona Snapshot (k8s-halo-base)\n"
        "  2: Baseline eval — scenario suite "
        "(5 easy / 10 mid / 10 hard / 5 insane, White Circle logging)\n"
        "  3: Teacher traces — same suite "
        "(verified SFT JSONL + White Circle logging)\n"
    )
    choice = input("Select mode [1/2/3]: ").strip()
    if choice not in {"1", "2", "3"}:
        raise SystemExit("Invalid mode; choose 1, 2, or 3")
    return choice


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Halo K8s Agent — Daytona + OpenRouter + White Circle. "
            "Difficulty flags select which scenarios to run (default: all)."
        )
    )
    parser.add_argument(
        "--mode",
        choices=("1", "2", "3"),
        help="1=build snapshot, 2=baseline suite, 3=teacher suite (skips interactive prompt)",
    )
    parser.add_argument(
        "--easy",
        action="store_true",
        help="Include easy scenarios only (combine with other difficulty flags)",
    )
    parser.add_argument(
        "--mid",
        action="store_true",
        help="Include mid scenarios",
    )
    parser.add_argument(
        "--hard",
        action="store_true",
        help="Include hard scenarios (e.g. python setup_and_run.py --mode 2 --hard)",
    )
    parser.add_argument(
        "--insane",
        action="store_true",
        help="Include insane scenarios",
    )
    parser.add_argument(
        "--from",
        dest="from_difficulty",
        choices=DIFFICULTY_ORDER,
        help="Start at this difficulty and continue through harder ones (e.g. --from hard → hard+insane)",
    )
    parser.add_argument(
        "--only",
        dest="only_difficulty",
        choices=DIFFICULTY_ORDER,
        help="Run a single difficulty tier (alias for one of --easy/--mid/--hard/--insane)",
    )
    parser.add_argument(
        "--detach",
        action="store_true",
        help=(
            "Run the full suite inside the Daytona sandbox (nohup) and exit. "
            "Survives closing the laptop; use --status/--fetch later."
        ),
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Print status of a detached suite (see last_detach.json or --sandbox-id)",
    )
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="Download detached suite report/episodes from the sandbox to this folder",
    )
    parser.add_argument(
        "--sandbox-id",
        default="",
        help="Daytona sandbox id for --status/--fetch (default: last_detach.json)",
    )
    parser.add_argument(
        "--delete-sandbox",
        action="store_true",
        help="With --fetch/--status: delete the detached sandbox after reading it",
    )
    return parser.parse_args(argv)


def select_faults(args: argparse.Namespace) -> list[str]:
    """Resolve which scenario ids to run from CLI difficulty flags."""
    selected: set[str] = set()
    for name in DIFFICULTY_ORDER:
        if getattr(args, name, False):
            selected.add(name)
    if args.only_difficulty:
        selected.add(args.only_difficulty)
    if args.from_difficulty:
        start = DIFFICULTY_ORDER.index(args.from_difficulty)
        selected.update(DIFFICULTY_ORDER[start:])
    if not selected:
        return list(FAULT_FAMILIES)
    ordered_diffs = [d for d in DIFFICULTY_ORDER if d in selected]
    faults = [fid for fid in FAULT_FAMILIES if SCENARIO_META[fid]["difficulty"] in selected]
    if not faults:
        raise SystemExit(f"no scenarios match difficulties: {', '.join(ordered_diffs)}")
    print(
        f"Difficulty filter: {', '.join(ordered_diffs)} "
        f"→ {len(faults)} scenario(s): {', '.join(faults)}"
    )
    return faults


def import_daytona():
    """Daytona SDK 2.x: clients on root, snapshot/sandbox types under daytona.v0."""
    try:
        from daytona import Daytona, DaytonaConfig
        from daytona.v0 import CreateSandboxFromSnapshotParams, Resources
    except ImportError as exc:
        raise SystemExit(
            'daytona v0 SDK missing. From halo-private run:\n'
            '  .\\.venv\\Scripts\\pip install -r ft-gemma-k8s\\gym\\requirements.txt\n'
            'Required: daytona[v0-sdk]>=2,<3'
        ) from exc
    return Daytona, DaytonaConfig, CreateSandboxFromSnapshotParams, Resources


def build_daytona_client(values: dict[str, str] | None = None):
    Daytona, DaytonaConfig, _, _ = import_daytona()
    api_key = (values or {}).get("DAYTONA_API_KEY") or os.environ.get("DAYTONA_API_KEY") or ""
    api_key = api_key.strip()
    if not api_key:
        raise SystemExit("DAYTONA_API_KEY is required")
    # SDK 2.x uses Daytona Cloud; api_url is not accepted on DaytonaConfig.
    return Daytona(DaytonaConfig(api_key=api_key))


def build_snapshot() -> None:
    build_script = SNAPSHOT_DIR / "build_snapshot.py"
    print(f"\nLaunching {build_script} ...")
    # Re-exec in-process so DAYTONA_API_KEY from this session is visible.
    sys.path.insert(0, str(SNAPSHOT_DIR))
    import build_snapshot as bs  # noqa: PLC0415 — host CLI entry

    code = bs.main()
    if code != 0:
        raise SystemExit(code)


def sandbox_env(values: dict[str, str], *, fault_family: str, mode: str) -> dict[str, str]:
    return {
        "MODEL_NAME": values["MODEL_NAME"],
        "API_BASE_URL": values["API_BASE_URL"],
        "MODEL_API_KEY": values["OPENROUTER_API_KEY"],
        "OPENROUTER_API_KEY": values["OPENROUTER_API_KEY"],
        "WHITECIRCLE_API_KEY": values["WHITECIRCLE_API_KEY"],
        "WHITECIRCLE_ENVIRONMENT_ID": values["WHITECIRCLE_ENVIRONMENT_ID"],
        "WHITECIRCLE_REGION": values.get("WHITECIRCLE_REGION", "us"),
        "FAULT_FAMILY": fault_family,
        "RUN_MODE": mode,
        "KUBECONFIG": "/etc/rancher/k3s/k3s.yaml",
        "HALO_EPISODE_WALL_SECONDS": str(EPISODE_WALL_SECONDS),
        "HALO_MAX_STEPS": str(MAX_STEPS),
    }


def _exec(sandbox, command: str, *, timeout: int = 600) -> tuple[int, str, str]:
    """Run a shell command in the sandbox; tolerate SDK response shape differences."""
    result = sandbox.process.exec(command, timeout=timeout)
    # Daytona SDK variants expose exit_code/result or similar attributes.
    exit_code = getattr(result, "exit_code", None)
    if exit_code is None:
        exit_code = getattr(result, "code", 0)
    stdout = getattr(result, "result", None)
    if stdout is None:
        stdout = getattr(result, "stdout", "") or ""
    stderr = getattr(result, "stderr", "") or ""
    return int(exit_code or 0), str(stdout), str(stderr)


def _is_daytona_timeout(exc: BaseException) -> bool:
    text = str(exc).lower()
    return (
        "timed out" in text
        or "timeout" in text
        or "read timeout" in text
        or "proxy.app.daytona.io" in text
    )


def _exec_with_retry(
    sandbox,
    command: str,
    *,
    timeout: int,
    retries: int = 3,
    label: str = "exec",
) -> tuple[int, str, str]:
    """Retry Daytona proxy read timeouts; keep each attempt under a short proxy budget."""
    last_exc: BaseException | None = None
    for attempt in range(1, retries + 1):
        try:
            return _exec(sandbox, command, timeout=timeout)
        except Exception as exc:  # noqa: BLE001 — remote SDK/network errors
            last_exc = exc
            if not _is_daytona_timeout(exc) or attempt >= retries:
                raise
            print(
                f"[daytona] {label} timed out (attempt {attempt}/{retries}); retrying in 5s ...",
                file=sys.stderr,
                flush=True,
            )
            time.sleep(5)
    assert last_exc is not None
    raise last_exc


def _run_fault_phases(sandbox, fault: str) -> dict:
    """Split fault setup across short Daytona execs to avoid proxy.app.daytona.io read timeouts."""
    fg = "python3 /opt/halo/fault_generator.py"

    print("  phase reset ...")
    code, out, err = _exec_with_retry(
        sandbox, f"{fg} --phase reset", timeout=180, label="fault reset"
    )
    print(out)
    if err:
        print(err, file=sys.stderr)
    if code != 0:
        raise RuntimeError(f"fault reset failed for {fault}: exit {code}")

    print("  phase apply baseline ...")
    code, out, err = _exec_with_retry(
        sandbox, f"{fg} --phase apply", timeout=180, label="fault apply"
    )
    print(out)
    if err:
        print(err, file=sys.stderr)
    if code != 0:
        raise RuntimeError(f"fault apply failed for {fault}: exit {code}")

    print("  phase wait Ready+HTTP (chunked) ...")
    uid = ""
    wait_ok = False
    for attempt in range(1, 7):  # up to ~6 * 75s of in-sandbox wait, each proxy call short
        code, out, err = _exec_with_retry(
            sandbox,
            f"{fg} --phase wait --wait-seconds 70",
            timeout=100,
            label=f"fault wait#{attempt}",
        )
        print(out)
        if err:
            print(err, file=sys.stderr)
        if code == 0:
            wait_ok = True
            for line in out.splitlines():
                if line.startswith("HALO_PHASE=wait_ok UID="):
                    uid = line.split("UID=", 1)[1].strip()
            if not uid:
                # Fallback: ask inject path / kubectl via a tiny wait already printed UID line.
                for line in out.splitlines():
                    if "baseline Deployment UID=" in line:
                        uid = line.split("UID=", 1)[1].strip()
            break
        if code == 2:
            print(f"  baseline still pending (wait chunk {attempt}/6)")
            continue
        raise RuntimeError(f"fault wait failed for {fault}: exit {code}")
    if not wait_ok:
        raise RuntimeError(f"baseline did not become Ready+HTTP200 for {fault}")

    print(f"  phase inject {fault!r} ...")
    code, out, err = _exec_with_retry(
        sandbox,
        f"{fg} {fault} --phase inject",
        timeout=120,
        label="fault inject",
    )
    print(out)
    if err:
        print(err, file=sys.stderr)
    if code != 0:
        raise RuntimeError(f"fault inject failed for {fault}: exit {code}")
    meta = extract_json_object(out)
    if uid and not meta.get("deployment_uid"):
        meta["deployment_uid"] = uid
    return meta


def extract_json_object(text: str) -> dict:
    """Parse a JSON object from sandbox stdout without greedy brace matching.

    Fault generator logs include kubectl patch payloads with braces; a greedy
    regex would swallow from the first brace to the last and break parsing.
    Prefer an explicit HALO_FAULT_META= / HALO_AGENT_RESULT= line, then the
    last standalone JSON line, then balanced objects scanned left-to-right.
    """
    text = (text or "").strip()
    if not text:
        raise ValueError("empty command output; expected JSON")

    for prefix in ("HALO_FAULT_META=", "HALO_AGENT_RESULT="):
        for line in reversed(text.splitlines()):
            line = line.strip()
            if line.startswith(prefix):
                return json.loads(line[len(prefix) :])

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    for line in reversed(text.splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            return json.loads(line)
        except json.JSONDecodeError:
            continue

    objects: list[str] = []
    start = None
    depth = 0
    in_string = False
    escape = False
    for i, ch in enumerate(text):
        if start is None:
            if ch == "{":
                start = i
                depth = 1
                in_string = False
                escape = False
            continue
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start is not None:
                objects.append(text[start : i + 1])
                start = None

    for candidate in reversed(objects):
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue
    raise ValueError(f"no JSON object in command output:\n{text[-2000:]}")


def append_sft_trace(payload: dict) -> None:
    if not payload.get("sft_candidate"):
        return
    record = {
        "messages": payload.get("trajectory") or [],
        "fault_family": payload.get("fault_family"),
        "difficulty": payload.get("difficulty"),
        "session_id": payload.get("session_id"),
        "reward": payload.get("reward"),
        "verifier": payload.get("verifier"),
        "model": payload.get("model"),
        "deployment_uid_before": payload.get("deployment_uid_before"),
        "deployment_uid_after": payload.get("deployment_uid_after"),
    }
    SFT_TRACES.parent.mkdir(parents=True, exist_ok=True)
    with SFT_TRACES.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"Appended verified SFT trace to {SFT_TRACES}")


def sync_agent_scripts(sandbox) -> None:
    """Push latest host scripts + faults package into the sandbox (no full snapshot rebuild)."""
    mapping = {
        SNAPSHOT_DIR / "fault_generator.py": "/opt/halo/fault_generator.py",
        SNAPSHOT_DIR / "sandbox_agent.py": "/opt/halo/sandbox_agent.py",
        SNAPSHOT_DIR / "suite_runner.py": "/opt/halo/suite_runner.py",
        SNAPSHOT_DIR / "start_k8s.sh": "/opt/halo/start_k8s.sh",
    }
    print("Syncing agent scripts into sandbox /opt/halo ...")
    for local, remote in mapping.items():
        if not local.is_file():
            raise FileNotFoundError(local)
        sandbox.fs.upload_file(str(local), remote)
        print(f"  uploaded {local.name} -> {remote}")

    faults_root = ROOT / "faults"
    if not faults_root.is_dir():
        raise FileNotFoundError(faults_root)
    _exec(
        sandbox,
        "mkdir -p /opt/halo/faults/eval /opt/halo/faults/gym /opt/halo/faults/utils",
        timeout=60,
    )
    uploaded = 0
    for path in sorted(faults_root.rglob("*")):
        if not path.is_file() or path.suffix != ".py":
            continue
        rel = path.relative_to(ROOT).as_posix()
        remote = f"/opt/halo/{rel}"
        sandbox.fs.upload_file(str(path), remote)
        uploaded += 1
    print(f"  uploaded faults package ({uploaded} files) -> /opt/halo/faults/")
    _exec(sandbox, "chmod +x /opt/halo/start_k8s.sh", timeout=60)


def run_one_fault_episode(sandbox, *, fault: str, agent_mode: str) -> dict:
    """Inject one scenario and run the agent once. Returns the episode payload."""
    scenario = SCENARIO_META[fault]
    difficulty = scenario["difficulty"]
    # Never leak scenario id / summary hints into the agent prompt.
    reveal = "false"
    summary = ""
    print(f"\n===== Scenario: {fault} ({difficulty}) =====")
    print(f"Preparing scenario {fault!r} in short Daytona phases ...")
    meta = _run_fault_phases(sandbox, fault)
    uid = meta["deployment_uid"]
    print(f"Baseline Deployment UID: {uid}")
    print(f"reveal_fault={reveal} difficulty={difficulty}")

    # Give the fault a moment to surface.
    time.sleep(5)

    print(f"Running sandbox_agent.py in background (mode={agent_mode}, scenario={fault}) ...")
    payload = _run_agent_background(
        sandbox,
        fault=fault,
        uid=uid,
        difficulty=difficulty,
        reveal=reveal,
        summary=summary,
        agent_mode=agent_mode,
    )
    print("\n=== Episode summary ===")
    print(
        json.dumps(
            {
                "fault_family": fault,
                "difficulty": difficulty,
                "success": payload.get("success"),
                "reward": payload.get("reward"),
                "turns": payload.get("turns"),
                "max_turns": payload.get("max_turns"),
                "session_id": payload.get("session_id"),
                "verifier": payload.get("verifier"),
                "sft_candidate": payload.get("sft_candidate"),
                "error": payload.get("error"),
            },
            indent=2,
        )
    )
    if agent_mode == "teacher":
        append_sft_trace(payload)
    summary_path = ROOT / f"last_run_{agent_mode}_{fault}.json"
    summary_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote full payload to {summary_path}")
    return payload


def _run_agent_background(
    sandbox,
    *,
    fault: str,
    uid: str,
    difficulty: str,
    reveal: str,
    summary: str,
    agent_mode: str,
) -> dict:
    """Start the agent with nohup and poll a log file with short Daytona execs."""
    log_path = f"/tmp/halo_agent_{fault}.log"
    pid_path = f"/tmp/halo_agent_{fault}.pid"
    cmd = (
        f"HALO_MAX_STEPS={MAX_STEPS} "
        f"HALO_EPISODE_WALL_SECONDS={EPISODE_WALL_SECONDS} "
        "python3 /opt/halo/sandbox_agent.py "
        f"--fault-family {fault} "
        f"--deployment-uid {uid} "
        f"--difficulty {difficulty} "
        f"--reveal-fault {reveal} "
        f"--summary {json.dumps(summary)} "
        f"--mode {agent_mode}"
    )
    start = (
        f"rm -f {log_path} {pid_path}; "
        f"nohup bash -lc {json.dumps(cmd)} > {log_path} 2>&1 & "
        f"echo $! > {pid_path}; "
        f"echo HALO_AGENT_STARTED=$(cat {pid_path})"
    )
    code, out, err = _exec_with_retry(sandbox, start, timeout=60, label=f"agent-start {fault}")
    print(out)
    if err:
        print(err, file=sys.stderr)
    if code != 0:
        raise RuntimeError(f"failed to start agent for {fault}: exit {code}")

    # Host waits slightly longer than the in-agent wall clock so a finished
    # HALO_AGENT_RESULT is almost always visible before we declare timeout.
    print(
        f"Agent poll budget: {AGENT_POLL_SECONDS}s "
        f"(wall={EPISODE_WALL_SECONDS}s, max_steps={MAX_STEPS})",
        flush=True,
    )
    deadline = time.time() + AGENT_POLL_SECONDS
    last_tail = ""

    def _kill_agent() -> None:
        _exec(
            sandbox,
            f"pid=$(cat {pid_path} 2>/dev/null || true); "
            f"if [ -n \"$pid\" ]; then kill \"$pid\" 2>/dev/null || true; "
            f"sleep 1; kill -9 \"$pid\" 2>/dev/null || true; fi",
            timeout=30,
        )

    def _poll_once() -> str:
        _code, out, err = _exec_with_retry(
            sandbox,
            (
                f"if grep -q '^HALO_AGENT_RESULT=' {log_path} 2>/dev/null; then "
                f"grep '^HALO_AGENT_RESULT=' {log_path} | tail -n 1; "
                f"echo HALO_AGENT_DONE=1; "
                f"elif [ -f {pid_path} ] && kill -0 \"$(cat {pid_path})\" 2>/dev/null; then "
                f"echo HALO_AGENT_RUNNING=1; "
                f"grep '^HALO_AGENT_TURN=' {log_path} 2>/dev/null | tail -n 1 || true; "
                f"tail -n 20 {log_path} 2>/dev/null || true; "
                f"else "
                f"echo HALO_AGENT_EXITED=1; tail -n 80 {log_path} 2>/dev/null || true; "
                f"fi"
            ),
            timeout=60,
            retries=3,
            label=f"agent-poll {fault}",
        )
        print(out)
        if err:
            print(err, file=sys.stderr)
        return out

    while time.time() < deadline:
        if STOP_FILE.exists():
            _kill_agent()
            raise RuntimeError(f"stopped while agent running for {fault}")
        out = _poll_once()
        if "HALO_AGENT_DONE=1" in out:
            return extract_json_object(out)
        if "HALO_AGENT_EXITED=1" in out and "HALO_AGENT_RESULT=" not in out:
            raise RuntimeError(
                f"agent exited without result for {fault}. Tail:\n{out[-2000:]}"
            )
        if out.strip() and out.strip() != last_tail:
            last_tail = out.strip()
        time.sleep(8)

    print(f"[suite] poll deadline hit for {fault}; killing agent and salvaging log", flush=True)
    _kill_agent()
    time.sleep(2)
    out = _poll_once()
    if "HALO_AGENT_RESULT=" in out:
        return extract_json_object(out)
    raise TimeoutError(
        f"agent poll deadline exceeded for {fault} "
        f"after {AGENT_POLL_SECONDS}s (max_steps={MAX_STEPS}). Tail:\n{out[-2000:]}"
    )


def _write_suite_report(agent_mode: str, suite: list[dict], *, stopped: bool = False) -> Path:
    passed = sum(1 for row in suite if row.get("success"))
    by_diff: dict[str, dict[str, int]] = {}
    for row in suite:
        diff = str(row.get("difficulty") or "unknown")
        bucket = by_diff.setdefault(diff, {"passed": 0, "failed": 0})
        if row.get("success"):
            bucket["passed"] += 1
        else:
            bucket["failed"] += 1
    report = {
        "mode": agent_mode,
        "episodes": len(suite),
        "passed": passed,
        "failed": len(suite) - passed,
        "stopped_early": stopped,
        "by_difficulty": by_diff,
        "results": suite,
    }
    report_path = ROOT / f"last_suite_{agent_mode}.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("\n===== Suite complete =====" if not stopped else "\n===== Suite stopped early =====")
    print(json.dumps(report, indent=2))
    print(f"Wrote suite report to {report_path}")
    return report_path


def run_sandbox_suite(
    values: dict[str, str],
    *,
    mode: str,
    faults: list[str] | None = None,
) -> None:
    """Run one agent episode per selected fault family in one sandbox."""
    _, _, CreateSandboxFromSnapshotParams, Resources = import_daytona()
    agent_mode = "teacher" if mode == "3" else "baseline"
    suite_faults = list(faults) if faults is not None else list(FAULT_FAMILIES)
    if not suite_faults:
        raise SystemExit("no scenarios selected")
    # Seed env with first family; per-episode fault is passed on the CLI to the agent.
    env_vars = sandbox_env(values, fault_family=suite_faults[0], mode=mode)

    if STOP_FILE.exists():
        STOP_FILE.unlink()
        print(f"Removed stale {STOP_FILE.name} from a previous run.")

    print(
        f"\nCreating sandbox from snapshot {SNAPSHOT_NAME!r} "
        f"(mode={mode}, episodes={len(suite_faults)}) ..."
    )
    print("Fault families:", ", ".join(suite_faults))
    print(
        f"To STOP the suite early: press Ctrl+C, or create an empty file at:\n  {STOP_FILE}"
    )
    daytona = build_daytona_client(values)
    sandbox = None
    suite: list[dict] = []
    stopped = False
    try:
        params = CreateSandboxFromSnapshotParams(
            snapshot=SNAPSHOT_NAME,
            env_vars=env_vars,
            **_optional_resources(CreateSandboxFromSnapshotParams, Resources),
        )
        sandbox = daytona.v0.create(params, timeout=180)
        print(f"Sandbox ready: id={getattr(sandbox, 'id', getattr(sandbox, 'name', 'unknown'))}")
        sync_agent_scripts(sandbox)

        print("Starting k3s ...")
        code, out, err = _exec(sandbox, "bash /opt/halo/start_k8s.sh", timeout=300)
        print(out)
        if err:
            print(err, file=sys.stderr)
        if code != 0:
            raise SystemExit(f"start_k8s.sh failed with exit {code}")

        for fault in suite_faults:
            if STOP_FILE.exists():
                print(f"\nStop requested via {STOP_FILE.name}. Ending suite after completed episodes.")
                STOP_FILE.unlink(missing_ok=True)
                stopped = True
                break
            try:
                payload = run_one_fault_episode(sandbox, fault=fault, agent_mode=agent_mode)
                suite.append(
                    {
                        "fault_family": fault,
                        "difficulty": SCENARIO_META[fault]["difficulty"],
                        "success": bool(payload.get("success")),
                        "reward": payload.get("reward"),
                        "turns": payload.get("turns"),
                        "session_id": payload.get("session_id"),
                        "error": payload.get("error"),
                    }
                )
            except Exception as exc:  # noqa: BLE001 — continue remaining families
                print(f"[suite] {fault} failed: {exc}", file=sys.stderr)
                suite.append(
                    {
                        "fault_family": fault,
                        "difficulty": SCENARIO_META[fault]["difficulty"],
                        "success": False,
                        "reward": 0.0,
                        "error": str(exc),
                    }
                )
                if STOP_FILE.exists():
                    print(f"\nStop requested via {STOP_FILE.name}. Ending suite.")
                    STOP_FILE.unlink(missing_ok=True)
                    stopped = True
                    break
    except KeyboardInterrupt:
        stopped = True
        print("\nKeyboardInterrupt — stopping suite after cleanup.", file=sys.stderr)
    finally:
        print("Deleting sandbox ...")
        try:
            if sandbox is not None:
                daytona.v0.delete(sandbox)
        except Exception as exc:  # noqa: BLE001
            print(f"sandbox delete warning: {exc}", file=sys.stderr)
        close = getattr(daytona, "close", None)
        if callable(close):
            try:
                close()
            except Exception as exc:  # noqa: BLE001
                print(f"daytona close warning: {exc}", file=sys.stderr)
        _write_suite_report(agent_mode, suite, stopped=stopped)


def _optional_resources(params_cls, Resources):
    """Pass resources only if the installed SDK model accepts the field."""
    fields = getattr(params_cls, "model_fields", None) or getattr(params_cls, "__fields__", {})
    if "resources" in fields:
        return {"resources": Resources(cpu=2, memory=4, disk=10)}
    return {}


def _detach_lifecycle_kwargs(params_cls) -> dict:
    """Keep detached sandboxes alive while the suite runs unattended."""
    fields = getattr(params_cls, "model_fields", None) or getattr(params_cls, "__fields__", {})
    out: dict = {}
    if "auto_stop_interval" in fields:
        out["auto_stop_interval"] = 0  # never auto-stop on idle
    if "auto_delete_interval" in fields:
        out["auto_delete_interval"] = -1  # never auto-delete
    if "ttl_minutes" in fields:
        out["ttl_minutes"] = 0  # no wall-clock TTL
    if "ephemeral" in fields:
        out["ephemeral"] = False
    return out


def _sandbox_id(sandbox) -> str:
    return str(getattr(sandbox, "id", None) or getattr(sandbox, "name", "") or "")


def _load_detach_state(sandbox_id: str = "") -> dict:
    if sandbox_id:
        return {"sandbox_id": sandbox_id}
    if not DETACH_STATE.exists():
        raise SystemExit(
            f"No {DETACH_STATE.name}; pass --sandbox-id or start with --detach first."
        )
    return json.loads(DETACH_STATE.read_text(encoding="utf-8"))


def _get_sandbox(daytona, sandbox_id: str):
    return daytona.v0.get(sandbox_id)


def run_detached_suite(
    values: dict[str, str],
    *,
    mode: str,
    faults: list[str],
) -> None:
    """Start the suite inside Daytona and return immediately (laptop-safe)."""
    _, _, CreateSandboxFromSnapshotParams, Resources = import_daytona()
    agent_mode = "teacher" if mode == "3" else "baseline"
    suite_faults = list(faults)
    if not suite_faults:
        raise SystemExit("no scenarios selected")
    env_vars = sandbox_env(values, fault_family=suite_faults[0], mode=mode)
    daytona = build_daytona_client(values)
    params = CreateSandboxFromSnapshotParams(
        snapshot=SNAPSHOT_NAME,
        env_vars=env_vars,
        **_optional_resources(CreateSandboxFromSnapshotParams, Resources),
        **_detach_lifecycle_kwargs(CreateSandboxFromSnapshotParams),
    )
    print(
        f"\nCreating DETACHED sandbox from {SNAPSHOT_NAME!r} "
        f"(episodes={len(suite_faults)}, reveal=false) ..."
    )
    sandbox = daytona.v0.create(params, timeout=180)
    sid = _sandbox_id(sandbox)
    print(f"Sandbox ready: id={sid}")
    sync_agent_scripts(sandbox)

    print("Starting k3s ...")
    code, out, err = _exec(sandbox, "bash /opt/halo/start_k8s.sh", timeout=300)
    print(out)
    if err:
        print(err, file=sys.stderr)
    if code != 0:
        raise SystemExit(f"start_k8s.sh failed with exit {code}")

    faults_csv = ",".join(suite_faults)
    start = (
        "mkdir -p /tmp/halo_suite; "
        "rm -f /tmp/halo_suite/suite.pid /tmp/halo_suite/status.json; "
        f"nohup env PYTHONPATH=/opt/halo HALO_MAX_STEPS={MAX_STEPS} "
        f"HALO_EPISODE_WALL_SECONDS={EPISODE_WALL_SECONDS} "
        f"python3 /opt/halo/suite_runner.py --mode {agent_mode} "
        f"--faults {json.dumps(faults_csv)} "
        "> /tmp/halo_suite/nohup.out 2>&1 & "
        "echo $! > /tmp/halo_suite/suite.pid; "
        "echo HALO_SUITE_STARTED=$(cat /tmp/halo_suite/suite.pid)"
    )
    code, out, err = _exec_with_retry(sandbox, start, timeout=60, label="detach-start")
    print(out)
    if err:
        print(err, file=sys.stderr)
    if code != 0:
        raise SystemExit(f"failed to start detached suite: exit {code}")

    state = {
        "sandbox_id": sid,
        "mode": mode,
        "agent_mode": agent_mode,
        "faults": suite_faults,
        "reveal_fault": False,
        "started_at": time.time(),
        "auto_stop_interval": 0,
        "note": "Suite runs inside Daytona; closing the laptop is OK.",
    }
    DETACH_STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    print(
        "\nDetached suite is running in Daytona (survives laptop sleep/close).\n"
        f"  state file: {DETACH_STATE}\n"
        f"  sandbox id: {sid}\n"
        "Check progress later:\n"
        f"  python setup_and_run.py --status\n"
        f"  python setup_and_run.py --fetch\n"
        "No extra cloud account is required beyond Daytona + your API keys in .env.\n"
        "Keep the Daytona sandbox billed/running until --fetch (auto-stop is disabled)."
    )
    close = getattr(daytona, "close", None)
    if callable(close):
        try:
            close()
        except Exception as exc:  # noqa: BLE001
            print(f"daytona close warning: {exc}", file=sys.stderr)


def detached_status(values: dict[str, str], *, sandbox_id: str = "") -> None:
    state = _load_detach_state(sandbox_id)
    sid = state["sandbox_id"]
    daytona = build_daytona_client(values)
    sandbox = _get_sandbox(daytona, sid)
    code, out, err = _exec_with_retry(
        sandbox,
        (
            "echo HALO_SANDBOX_ID=$(hostname); "
            "if [ -f /tmp/halo_suite/status.json ]; then echo '---status---'; cat /tmp/halo_suite/status.json; fi; "
            "if [ -f /tmp/halo_suite/suite.pid ] && kill -0 \"$(cat /tmp/halo_suite/suite.pid)\" 2>/dev/null; "
            "then echo HALO_SUITE_RUNNING=1; else echo HALO_SUITE_RUNNING=0; fi; "
            "tail -n 40 /tmp/halo_suite/suite.log 2>/dev/null || tail -n 40 /tmp/halo_suite/nohup.out 2>/dev/null || true"
        ),
        timeout=60,
        label="detach-status",
    )
    print(out)
    if err:
        print(err, file=sys.stderr)
    if code != 0:
        raise SystemExit(f"status failed: exit {code}")


def detached_fetch(
    values: dict[str, str],
    *,
    sandbox_id: str = "",
    delete_sandbox: bool = False,
) -> None:
    state = _load_detach_state(sandbox_id)
    sid = state["sandbox_id"]
    agent_mode = state.get("agent_mode") or ("teacher" if state.get("mode") == "3" else "baseline")
    daytona = build_daytona_client(values)
    sandbox = _get_sandbox(daytona, sid)
    out_dir = ROOT / f"detached_{sid[:8]}"
    out_dir.mkdir(parents=True, exist_ok=True)

    code, out, err = _exec_with_retry(
        sandbox,
        "ls -la /tmp/halo_suite 2>/dev/null; "
        "if [ -f /tmp/halo_suite/report.json ]; then echo HALO_REPORT_READY=1; "
        "else echo HALO_REPORT_READY=0; fi",
        timeout=60,
        label="detach-list",
    )
    print(out)
    if err:
        print(err, file=sys.stderr)

    for remote_name, local_name in (
        ("report.json", f"last_suite_{agent_mode}.json"),
        ("status.json", "detach_status.json"),
        ("suite.log", "detach_suite.log"),
        ("progress.jsonl", "detach_progress.jsonl"),
        ("nohup.out", "detach_nohup.out"),
    ):
        remote = f"/tmp/halo_suite/{remote_name}"
        try:
            data = sandbox.fs.download_file(remote)
        except Exception as exc:  # noqa: BLE001
            print(f"  skip {remote_name}: {exc}")
            continue
        if isinstance(data, bytes):
            text = data.decode("utf-8", errors="replace")
        else:
            text = str(data)
        path = out_dir / local_name
        path.write_text(text, encoding="utf-8")
        print(f"  wrote {path}")
        if local_name.startswith("last_suite_"):
            (ROOT / local_name).write_text(text, encoding="utf-8")
            print(f"  also wrote {ROOT / local_name}")

    # Pull per-episode payloads if present.
    code, listing, _ = _exec(
        sandbox,
        "ls /tmp/halo_suite/episode_*.json 2>/dev/null || true",
        timeout=60,
    )
    for remote in (listing or "").split():
        remote = remote.strip()
        if not remote.endswith(".json"):
            continue
        try:
            data = sandbox.fs.download_file(remote)
        except Exception as exc:  # noqa: BLE001
            print(f"  skip {remote}: {exc}")
            continue
        name = Path(remote).name
        raw = data.decode("utf-8", errors="replace") if isinstance(data, bytes) else str(data)
        (out_dir / name).write_text(raw, encoding="utf-8")
        # Mirror host naming used by attached runs.
        fault = name.removeprefix("episode_").removesuffix(".json")
        (ROOT / f"last_run_{agent_mode}_{fault}.json").write_text(raw, encoding="utf-8")
        print(f"  wrote episode {fault}")

    if delete_sandbox:
        print(f"Deleting sandbox {sid} ...")
        try:
            daytona.v0.delete(sandbox)
        except Exception as exc:  # noqa: BLE001
            print(f"sandbox delete warning: {exc}", file=sys.stderr)
        DETACH_STATE.unlink(missing_ok=True)
    print(f"Fetch complete → {out_dir}")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    print("Halo K8s Agent — Daytona + OpenRouter + White Circle")
    print(f"Working directory: {ROOT}")
    values = load_or_prompt_env()

    if args.status:
        detached_status(values, sandbox_id=args.sandbox_id.strip())
        return 0
    if args.fetch:
        detached_fetch(
            values,
            sandbox_id=args.sandbox_id.strip(),
            delete_sandbox=args.delete_sandbox,
        )
        return 0

    mode = args.mode or choose_mode()
    faults = select_faults(args)

    if mode == "1":
        if any((args.easy, args.mid, args.hard, args.insane, args.from_difficulty, args.only_difficulty)):
            print("Note: difficulty flags are ignored for snapshot build (mode 1).")
        build_snapshot()
        return 0
    if mode in {"2", "3"}:
        if args.detach:
            run_detached_suite(values, mode=mode, faults=faults)
            return 0
        run_sandbox_suite(values, mode=mode, faults=faults)
        return 0
    return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        raise SystemExit(130)
