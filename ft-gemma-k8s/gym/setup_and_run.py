#!/usr/bin/env python3
"""Interactive host orchestrator for Daytona k8s-halo snapshot build and sandbox runs."""

from __future__ import annotations

import argparse
from functools import lru_cache
import io
import json
import os
import re
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Any

from dotenv import dotenv_values, set_key
from httpx import NetworkError, RemoteProtocolError, TimeoutException

from host.artifacts import backup_counts, backup_worker_artifacts
from host.run_state import DETACH_STATE

ROOT = Path(__file__).resolve().parent  # .../ft-gemma-k8s/gym
PROJECT = ROOT.parent  # .../ft-gemma-k8s
REPO_ROOT = PROJECT.parent  # .../halo-private
SNAPSHOT_DIR = ROOT / "snapshot"
ENV_PATH = REPO_ROOT / ".env"
SFT_TRACES = PROJECT / "sft" / "sft_traces.jsonl"
STOP_FILE = ROOT / "STOP"
SNAPSHOT_NAME = "k8s-halo-base"

DEFAULT_MODEL = "google/gemma-3-12b-it"
DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DIFFICULTY_ORDER = ("easy", "mid", "hard", "insane")


def load_scenarios(catalog: str = "eval") -> tuple[list[str], dict[str, dict]]:
    """Import frozen, aggregate eval, gym, or cascading fault catalogs."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from faults import SCENARIOS as _SCENARIOS
    from faults import difficulty_counts, scenario_ids

    if catalog not in {"frozen", "eval", "gym", "cascading"}:
        raise ValueError(f"unknown catalog: {catalog}")
    if catalog == "frozen":
        ids = [sid for sid in scenario_ids(catalog="eval") if _SCENARIOS[sid].get("set") == "eval"]
    else:
        ids = list(scenario_ids(catalog=catalog))
    meta = {
        sid: {
            "difficulty": _SCENARIOS[sid]["difficulty"],
            "summary": _SCENARIOS[sid]["summary"],
            "reveal_fault": False,
            "set": _SCENARIOS[sid].get("set", catalog),
        }
        for sid in ids
    }
    if catalog == "frozen":
        counts = {d: sum(item["difficulty"] == d for item in meta.values()) for d in DIFFICULTY_ORDER}
        if counts != {"easy": 5, "mid": 10, "hard": 10, "insane": 5} or len(ids) != 30:
            raise RuntimeError(f"frozen eval distribution must be 5/10/10/5 (30), got {counts}")
    elif catalog == "eval":
        counts = difficulty_counts(catalog=catalog)
        # Frozen 30 (5/10/10/5) + cascading 10 insane → 5/10/10/15 = 40.
        if (
            counts.get("easy") != 5
            or counts.get("mid") != 10
            or counts.get("hard") != 10
            or counts.get("insane") != 15
        ):
            raise RuntimeError(f"eval distribution must be 5/10/10/15 (30+cascading), got {counts}")
        if len(ids) != 40:
            raise RuntimeError(f"expected 40 eval scenarios (30+cascading), got {len(ids)}")
    elif catalog == "cascading":
        counts = difficulty_counts(catalog=catalog)
        if counts.get("insane") != 10 or len(ids) != 10:
            raise RuntimeError(f"cascading distribution must be 10 insane scenarios, got {counts} (total={len(ids)})")
    else:
        counts = difficulty_counts(catalog=catalog)
        if counts.get("mid") != 200 or counts.get("hard") != 200:
            raise RuntimeError(f"gym distribution must be mid=200 hard=200, got {counts}")
        if len(ids) != 400:
            raise RuntimeError(f"expected 400 gym scenarios, got {len(ids)}")
    return ids, meta


# Default to frozen eval; teacher runs switch to gym via --catalog / mode 3.
FAULT_FAMILIES, SCENARIO_META = load_scenarios("eval")


def load_agent_max_steps() -> int:
    """Read MAX_STEPS from sandbox_agent.py so host poll budget matches the agent."""
    text = (SNAPSHOT_DIR / "sandbox_agent.py").read_text(encoding="utf-8")
    match = re.search(r"^MAX_STEPS\s*=\s*(\d+)\s*$", text, re.MULTILINE)
    if not match:
        return 400
    return int(match.group(1))


MAX_STEPS = load_agent_max_steps()
# Wall clock per episode (seconds). Step budget is MAX_STEPS; this stops hung LLM calls.
EPISODE_WALL_SECONDS = min(MAX_STEPS * 40, 80 * 60)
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


def load_or_prompt_env(*, interactive: bool = True) -> dict[str, str]:
    """Load repo-root .env. With interactive=False (--yes), never prompt."""
    from host.providers import merge_infra, read_dotenv, resolve_provider

    existing = read_dotenv(ENV_PATH)
    # Migrate an older Baseten key if present.
    if "OPENROUTER_API_KEY" not in existing and existing.get("BASETEN_API_KEY"):
        existing["OPENROUTER_API_KEY"] = existing["BASETEN_API_KEY"]
    if existing.get("API_BASE_URL", "").startswith("https://inference.baseten.co"):
        existing["API_BASE_URL"] = DEFAULT_BASE_URL

    infra, missing_infra = merge_infra(existing, interactive=interactive)
    values: dict[str, str] = dict(infra)
    values["HALO_VERIFIER_RECOVERY"] = os.environ.get(
        "HALO_VERIFIER_RECOVERY", existing.get("HALO_VERIFIER_RECOVERY", "1")
    )

    if not interactive:
        # Default model stack from openrouter/.env MODEL_* unless caller overlays a provider.
        try:
            cfg = resolve_provider("openrouter", dotenv=existing)
            values.update(cfg.as_model_values())
        except SystemExit:
            # Allow provider-only runs to fill model later via --openai/--mistral.
            if existing.get("MODEL_NAME") and existing.get("API_BASE_URL") and (
                existing.get("OPENROUTER_API_KEY") or existing.get("MODEL_API_KEY")
            ):
                values["MODEL_NAME"] = existing["MODEL_NAME"]
                values["API_BASE_URL"] = existing["API_BASE_URL"]
                key = existing.get("MODEL_API_KEY") or existing.get("OPENROUTER_API_KEY") or ""
                values["MODEL_API_KEY"] = key
                values["OPENROUTER_API_KEY"] = key
                values["PROVIDER"] = "openrouter"
            else:
                # Infra-only; provider jobs will set model keys.
                values.setdefault("MODEL_NAME", DEFAULT_MODEL)
                values.setdefault("API_BASE_URL", DEFAULT_BASE_URL)
                values.setdefault("MODEL_API_KEY", "")
                values.setdefault("OPENROUTER_API_KEY", "")
                values.setdefault("PROVIDER", "openrouter")
        print(f"Loaded non-interactive env from {ENV_PATH}")
        return values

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
        elif key in values and values[key] and key != "OPENROUTER_API_KEY":
            values[key] = _confirm_override(key, values[key], secret=True)
        else:
            values[key] = _prompt(key, values.get(key, ""), secret=True)
        if not values[key]:
            raise SystemExit(f"{key} is required")

    values["MODEL_API_KEY"] = values["OPENROUTER_API_KEY"]
    values["PROVIDER"] = "openrouter"

    print("\n=== White Circle environment (Events API) ===")
    env_id = values.get("WHITECIRCLE_ENVIRONMENT_ID") or existing.get("WHITECIRCLE_ENVIRONMENT_ID", "")
    if env_id and "WHITECIRCLE_ENVIRONMENT_ID" not in missing_infra:
        values["WHITECIRCLE_ENVIRONMENT_ID"] = _confirm_override("WHITECIRCLE_ENVIRONMENT_ID", env_id)
    else:
        values["WHITECIRCLE_ENVIRONMENT_ID"] = _prompt(
            "WHITECIRCLE_ENVIRONMENT_ID (required for WC event logging)",
            env_id,
        )
    if not values["WHITECIRCLE_ENVIRONMENT_ID"]:
        raise SystemExit("WHITECIRCLE_ENVIRONMENT_ID is required for White Circle logging")

    region = values.get("WHITECIRCLE_REGION") or existing.get("WHITECIRCLE_REGION", "us")
    values["WHITECIRCLE_REGION"] = _confirm_override("WHITECIRCLE_REGION", region) if region else (
        _prompt("WHITECIRCLE_REGION", "us") or "us"
    )

    ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not ENV_PATH.exists():
        ENV_PATH.write_text("", encoding="utf-8")
    for key, value in values.items():
        if key in {"PROVIDER"}:
            continue
        set_key(str(ENV_PATH), key, value)
        os.environ[key] = value

    print(f"\nSaved credentials to {ENV_PATH} (gitignored via repo .env rules / local ignore).")
    return values


def choose_mode() -> str:
    print(
        "\n=== Run mode ===\n"
        "  1: Build/Rebuild Daytona Snapshot (k8s-halo-base)\n"
        "  2: Baseline eval — scenario suite "
        "(40 = frozen 30 + cascading 10; White Circle logging)\n"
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
        "--smoke",
        action="store_true",
        help=(
            "Quick dual-provider smoke: 2 parallel detached sandboxes (OpenAI + Mistral), "
            "start k3s baseline, assert Ready + HTTP 200 (no fault / no LLM episode). "
            "Requires OPENAI_* and MISTRAL_* in .env. Use --delete-sandbox to tear down after."
        ),
    )
    parser.add_argument(
        "--pilot",
        action="store_true",
        help=(
            "Credit-safe pilot: teacher (--mode 3) on gym --hard, first N faults "
            "(default 5), provider from --openai/--mistral (default openai), --detach. "
            "Example: --pilot --yes   or   --pilot --pilot-count 5 --mistral --yes"
        ),
    )
    parser.add_argument(
        "--pilot-count",
        type=int,
        default=5,
        help="With --pilot: number of hard faults to run (default 5)",
    )
    parser.add_argument(
        "--full-split",
        action="store_true",
        help=(
            "Full train split (teacher, gym, detach): 20 hard → OpenAI, "
            "50 mid + remaining 30 hard (=80) → Mistral DeepSeek. "
            "Uses OPENAI_* and MISTRAL_* from .env (model default deepseek-v4-1-flash-1017). "
            "Optional --parallel-sandboxes N (recommend ≤15 for Mistral ~22 RPS)."
        ),
    )
    parser.add_argument(
        "--extra300-split",
        action="store_true",
        help=(
            "Overnight +300 teacher split (gym g101–400, detach): "
            "150 hard → OpenAI, 150 mid → Mistral DeepSeek. "
            "30 sandboxes (15+15); each runs 10 contiguous unique fault "
            "families in order (no repeats across sandboxes)."
        ),
    )
    parser.add_argument(
        "--tui",
        action="store_true",
        help=(
            "Interactive control panel: observe, Modal vLLM serve, "
            "Daytona eval/fetch, teacher smoke/pilot"
        ),
    )
    parser.add_argument(
        "--observe",
        action="store_true",
        help="Print CLI observability dashboard (sandboxes, progress, SFT, budgets)",
    )
    parser.add_argument(
        "--observe-live",
        action="store_true",
        help="With --observe: probe all tracked Daytona sandboxes now",
    )
    parser.add_argument(
        "--observe-watch",
        nargs="?",
        const=15,
        type=int,
        default=0,
        metavar="SEC",
        help="With --observe: refresh every SEC seconds (default 15 if flag set; implies live probes)",
    )
    parser.add_argument(
        "--catalog",
        choices=("frozen", "eval", "gym", "cascading", "auto"),
        default="auto",
        help="Fault set: frozen=30 holdout, eval=40 aggregate, gym=400 train, cascading=10 holdout, auto=eval for mode 2 / gym for mode 3",
    )
    parser.add_argument(
        "--parallel-sandboxes",
        type=int,
        default=0,
        help=(
            "Split selected faults across N Daytona sandboxes with disjoint shards "
            "(sandbox i never starts on the same first fault as sandbox j). "
            "Example: --mode 3 --catalog gym --parallel-sandboxes 100 --detach"
        ),
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        metavar="N",
        help="After difficulty filters, keep only the first N faults (smoke / partial runs)",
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
        "--status-parallel",
        action="store_true",
        help=(
            "Probe ALL sandboxes from last_parallel_detach.json / last_provider_routes.json "
            "and write gym/detached_parallel/STATUS_SUMMARY.json"
        ),
    )
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="Download detached suite report/episodes from the sandbox to this folder",
    )
    parser.add_argument(
        "--fetch-parallel",
        action="store_true",
        help=(
            "Download ALL sandboxes from last_parallel_detach.json / last_provider_routes.json "
            "into gym/detached_parallel/ and merge teacher SFT traces"
        ),
    )
    parser.add_argument(
        "--sandbox-id",
        default="",
        help="Daytona sandbox id for --status/--fetch (default: last_detach.json)",
    )
    parser.add_argument(
        "--delete-sandbox",
        action="store_true",
        help="With --fetch/--fetch-parallel/--status: delete sandbox(es) after reading",
    )
    from host.providers import add_provider_args

    add_provider_args(parser)
    return parser.parse_args(argv)


def resolve_catalog(args: argparse.Namespace, mode: str) -> str:
    if args.catalog == "auto":
        return "gym" if mode == "3" else "eval"
    return args.catalog


def guard_teacher_catalog(mode: str, catalog: str) -> None:
    """Keep frozen holdout scenarios out of teacher/SFT collection."""
    if mode == "3" and catalog != "gym":
        raise SystemExit(
            f"teacher mode only accepts --catalog gym; {catalog!r} is an evaluation holdout"
        )


def guard_teacher_faults(mode: str, faults: list[str]) -> None:
    """Reject direct helper calls that would teach from frozen evaluation cases."""
    if mode != "3":
        return
    rejected = [
        fault
        for fault in faults
        if SCENARIO_META.get(fault, {}).get("set") != "gym"
    ]
    if rejected:
        raise SystemExit(
            "teacher mode only accepts gym scenarios; refusing holdout cases: "
            + ", ".join(rejected[:5])
        )


def apply_catalog(catalog: str) -> None:
    """Swap module-level scenario tables for the chosen catalog."""
    global FAULT_FAMILIES, SCENARIO_META
    FAULT_FAMILIES, SCENARIO_META = load_scenarios(catalog)
    print(f"Catalog={catalog} → {len(FAULT_FAMILIES)} scenarios")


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


def apply_pilot_defaults(args: argparse.Namespace) -> None:
    """Mutate args for a small hard teacher pilot (credit-safe)."""
    if not getattr(args, "pilot", False):
        return
    n = max(1, int(getattr(args, "pilot_count", 5) or 5))
    args.mode = args.mode or "3"
    if getattr(args, "catalog", "auto") == "auto":
        args.catalog = "gym"
    args.hard = True
    args.easy = False
    args.mid = False
    args.insane = False
    args.from_difficulty = None
    args.only_difficulty = None
    args.detach = True
    args.yes = True
    if not (args.openai or args.mistral or args.openrouter or args.route):
        args.openai = True
    args._pilot_count = n
    prov = (
        "openai"
        if args.openai
        else "mistral"
        if args.mistral
        else "openrouter/route"
    )
    print(f"PILOT: mode={args.mode} catalog={args.catalog} hard first {n} provider={prov} --detach")


def apply_full_split_defaults(args: argparse.Namespace) -> None:
    """20 hard OpenAI + 80 mid/hard Mistral teacher run."""
    if not getattr(args, "full_split", False):
        return
    args.mode = "3"
    args.catalog = "gym"
    args.detach = True
    args.yes = True
    args.easy = False
    args.mid = False
    args.hard = False
    args.insane = False
    args.from_difficulty = None
    args.only_difficulty = None
    args.openai = False
    args.mistral = False
    args.openrouter = False
    args.route = []
    args._full_split = True
    print(
        "FULL-SPLIT: teacher gym — OpenAI 20 hard + Mistral DeepSeek 80 "
        "(50 mid + 30 hard), --detach"
    )


EXTRA300_G_LO = 101
EXTRA300_G_HI = 400
EXTRA300_MAX_SANDBOXES = 30
EXTRA300_FAULTS_PER_SANDBOX = 10
_G_INDEX_RE = re.compile(r"_g(\d+)(?:_|$)")


def fault_g_index(fid: str) -> int | None:
    m = _G_INDEX_RE.search(fid)
    return int(m.group(1)) if m else None


def apply_extra300_split_defaults(args: argparse.Namespace) -> None:
    """g101–400 teacher: 150 hard OpenAI + 150 mid Mistral; ≤30 sandboxes total."""
    if not getattr(args, "extra300_split", False):
        return
    if getattr(args, "full_split", False):
        raise SystemExit("use either --full-split or --extra300-split, not both")
    args.mode = "3"
    args.catalog = "gym"
    args.detach = True
    args.yes = True
    args.easy = False
    args.mid = False
    args.hard = False
    args.insane = False
    args.from_difficulty = None
    args.only_difficulty = None
    args.openai = False
    args.mistral = False
    args.openrouter = False
    args.route = []
    requested = int(getattr(args, "parallel_sandboxes", 0) or 0)
    if requested <= 0:
        args.parallel_sandboxes = EXTRA300_MAX_SANDBOXES
    elif requested > EXTRA300_MAX_SANDBOXES:
        print(
            f"Warning: --parallel-sandboxes={requested} exceeds overnight max "
            f"{EXTRA300_MAX_SANDBOXES}; clamping to {EXTRA300_MAX_SANDBOXES}.",
            file=sys.stderr,
        )
        args.parallel_sandboxes = EXTRA300_MAX_SANDBOXES
    args._extra300_split = True
    print(
        "EXTRA300-SPLIT: teacher gym g101–400 — OpenAI 150 hard + "
        f"Mistral DeepSeek 150 mid, --detach, sandboxes≤{EXTRA300_MAX_SANDBOXES} "
        f"(total={args.parallel_sandboxes})"
    )


def build_full_split_jobs(dotenv: dict[str, str]) -> list[dict]:
    """OpenAI: hard[:20]; Mistral: all mid + hard[20:]."""
    from host.providers import MISTRAL_DEEPSEEK_RPS, MISTRAL_RECOMMENDED_MAX_PARALLEL, resolve_provider


    hard = [f for f in FAULT_FAMILIES if SCENARIO_META[f]["difficulty"] == "hard"]
    mid = [f for f in FAULT_FAMILIES if SCENARIO_META[f]["difficulty"] == "mid"]
    if len(hard) < 20:
        raise SystemExit(f"full-split needs ≥20 hard faults; catalog has {len(hard)}")
    openai_faults = hard[:20]
    mistral_faults = mid + hard[20:]
    print(
        f"FULL-SPLIT faults: openai_hard={len(openai_faults)} "
        f"mistral_mid={len(mid)} mistral_hard={len(hard[20:])} "
        f"mistral_total={len(mistral_faults)}"
    )
    print(
        f"Mistral DeepSeek limits: ~{MISTRAL_DEEPSEEK_RPS} RPS / 10M TPM — "
        f"recommend --parallel-sandboxes ≤ {MISTRAL_RECOMMENDED_MAX_PARALLEL}"
    )
    jobs = []
    for name, chunk, start, end in (
        ("openai", openai_faults, 1, len(openai_faults)),
        ("mistral", mistral_faults, 1, len(mistral_faults)),
    ):
        cfg = resolve_provider(name, dotenv=dotenv)
        jobs.append(
            {
                "provider": name,
                "faults": chunk,
                "from": start,
                "to": end,
                "config": cfg,
            }
        )
    return jobs


def build_extra300_split_jobs(
    dotenv: dict[str, str],
    *,
    total_sandboxes: int = EXTRA300_MAX_SANDBOXES,
) -> list[dict]:
    """OpenAI: hard g251–400 (150); Mistral: mid g101–250 (150).

    Each sandbox gets EXTRA300_FAULTS_PER_SANDBOX contiguous distinct families
    (no repeats across sandboxes). Default 30 sandboxes → 15+15 → 10 faults each.
    """
    from host.providers import MISTRAL_DEEPSEEK_RPS, resolve_provider

    def in_extra(fid: str) -> bool:
        g = fault_g_index(fid)
        return g is not None and EXTRA300_G_LO <= g <= EXTRA300_G_HI

    hard = sorted(
        (
            f
            for f in FAULT_FAMILIES
            if SCENARIO_META[f]["difficulty"] == "hard" and in_extra(f)
        ),
        key=lambda f: fault_g_index(f) or 0,
    )
    mid = sorted(
        (
            f
            for f in FAULT_FAMILIES
            if SCENARIO_META[f]["difficulty"] == "mid" and in_extra(f)
        ),
        key=lambda f: fault_g_index(f) or 0,
    )
    if len(hard) != 150 or len(mid) != 150:
        raise SystemExit(
            f"extra300-split expects 150 mid + 150 hard in g{EXTRA300_G_LO}–"
            f"{EXTRA300_G_HI}; got mid={len(mid)} hard={len(hard)}"
        )
    per = EXTRA300_FAULTS_PER_SANDBOX
    if len(hard) % per or len(mid) % per:
        raise SystemExit(
            f"extra300-split needs fault counts divisible by {per}; "
            f"got mid={len(mid)} hard={len(hard)}"
        )
    # Force equal boxes so every sandbox gets exactly `per` faults.
    need_each = len(hard) // per  # 15
    need_total = need_each * 2  # 30
    total = max(2, min(EXTRA300_MAX_SANDBOXES, int(total_sandboxes or EXTRA300_MAX_SANDBOXES)))
    if total != need_total:
        print(
            f"Note: extra300 uses {need_total} sandboxes "
            f"({need_each}/provider × {per} faults each); "
            f"requested total={total} ignored for exact 10-fault chunks.",
            file=sys.stderr,
        )
    openai_sb = need_each
    mistral_sb = need_each
    # Sanity: no cross-provider overlap and no internal dupes.
    all_ids = hard + mid
    if len(all_ids) != len(set(all_ids)):
        raise SystemExit("extra300-split: duplicate fault ids across mid/hard")
    print(
        f"EXTRA300-SPLIT faults: openai_hard={len(hard)} "
        f"mistral_mid={len(mid)}  sandboxes_total={openai_sb + mistral_sb} "
        f"(openai={openai_sb} mistral={mistral_sb})  "
        f"per_sandbox={per} contiguous unique"
    )
    print(
        f"Mistral DeepSeek limits: ~{MISTRAL_DEEPSEEK_RPS} RPS / 10M TPM — "
        f"overnight cap total sandboxes ≤ {EXTRA300_MAX_SANDBOXES}"
    )
    jobs = []
    for name, chunk, sb in (
        ("openai", hard, openai_sb),
        ("mistral", mid, mistral_sb),
    ):
        cfg = resolve_provider(name, dotenv=dotenv)
        jobs.append(
            {
                "provider": name,
                "faults": chunk,
                "from": 1,
                "to": len(chunk),
                "config": cfg,
                "sandboxes": sb,
                "chunk_size": per,
            }
        )
    return jobs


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
    api_key = (
        values.get("MODEL_API_KEY")
        or values.get("OPENROUTER_API_KEY")
        or ""
    )
    env = {
        "MODEL_NAME": values["MODEL_NAME"],
        "API_BASE_URL": values["API_BASE_URL"],
        "MODEL_API_KEY": api_key,
        "OPENROUTER_API_KEY": api_key,
        "PROVIDER": values.get("PROVIDER", "openrouter"),
        "WHITECIRCLE_API_KEY": values["WHITECIRCLE_API_KEY"],
        "WHITECIRCLE_ENVIRONMENT_ID": values["WHITECIRCLE_ENVIRONMENT_ID"],
        "WHITECIRCLE_REGION": values.get("WHITECIRCLE_REGION", "us"),
        # Do not export fault id into the sandbox env (would leak the scenario name).
        "RUN_MODE": mode,
        "KUBECONFIG": "/etc/rancher/k3s/k3s.yaml",
        "HALO_EPISODE_WALL_SECONDS": str(EPISODE_WALL_SECONDS),
        "HALO_MAX_STEPS": str(MAX_STEPS),
        # Optional agent knobs (host .env overrides; agent has its own defaults).
        "HALO_CHAT_KEEP_MESSAGES": values.get("HALO_CHAT_KEEP_MESSAGES", "16"),
        "HALO_GREEN_GRACE_TURNS": values.get("HALO_GREEN_GRACE_TURNS", "5"),
        "HALO_VERIFIER_RECOVERY": values.get("HALO_VERIFIER_RECOVERY", "1"),
    }
    if values.get("HALO_EVAL_SEED") is not None:
        env["HALO_EVAL_SEED"] = str(int(values["HALO_EVAL_SEED"]))
    return env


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


def start_k8s_in_sandbox(sandbox, *, timeout: int = 300) -> None:
    """Start k3s and wait for node Ready (does not apply the app baseline)."""
    code, out, err = _exec(sandbox, "bash /opt/halo/start_k8s.sh", timeout=timeout)
    print(out)
    if err:
        print(err, file=sys.stderr)
    if code != 0:
        raise RuntimeError(f"start_k8s.sh failed with exit {code}: {(err or out or '')[-800:]}")


def bootstrap_sandbox_baseline(sandbox, *, label: str = "baseline") -> str:
    """start_k8s + apply prod-app baseline until Ready + HTTP 200. Returns Deployment UID."""
    print(f"  [{label}] starting k3s ...")
    start_k8s_in_sandbox(sandbox)
    return apply_baseline_in_sandbox(sandbox, label=label)


def apply_baseline_in_sandbox(sandbox, *, label: str = "baseline") -> str:
    """Reset namespace, apply prod-app baseline, wait until Ready + HTTP 200.

    Returns deployment UID. Used by smoke and by fault inject setup.
    Requires k3s already running (see start_k8s_in_sandbox / bootstrap_sandbox_baseline).
    """
    fg = "python3 /opt/halo/fault_generator.py"

    print(f"  [{label}] phase reset ...")
    code, out, err = _exec_with_retry(
        sandbox, f"{fg} --phase reset", timeout=180, label="fault reset"
    )
    print(out)
    if err:
        print(err, file=sys.stderr)
    if code != 0:
        raise RuntimeError(f"fault reset failed ({label}): exit {code}")

    print(f"  [{label}] phase apply baseline ...")
    code, out, err = _exec_with_retry(
        sandbox, f"{fg} --phase apply", timeout=180, label="fault apply"
    )
    print(out)
    if err:
        print(err, file=sys.stderr)
    if code != 0:
        raise RuntimeError(f"fault apply failed ({label}): exit {code}")

    print(f"  [{label}] phase wait Ready+HTTP (chunked) ...")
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
                for line in out.splitlines():
                    if "baseline Deployment UID=" in line:
                        uid = line.split("UID=", 1)[1].strip()
            break
        if code == 2:
            print(f"  [{label}] baseline still pending (wait chunk {attempt}/6)")
            continue
        raise RuntimeError(f"fault wait failed ({label}): exit {code}")
    if not wait_ok:
        raise RuntimeError(f"baseline did not become Ready+HTTP200 ({label})")
    return uid


def _run_fault_phases(sandbox, fault: str) -> dict:
    """Split fault setup across short Daytona execs to avoid proxy.app.daytona.io read timeouts."""
    fg = "python3 /opt/halo/fault_generator.py"
    uid = apply_baseline_in_sandbox(sandbox, label=fault)

    print(f"  phase inject {fault!r} ...")
    # inject phase includes hard-check: must become !Ready or !HTTP200 (hosted).
    code, out, err = _exec_with_retry(
        sandbox,
        f"{fg} {fault} --phase inject",
        timeout=180,
        label="fault inject",
    )
    print(out)
    if err:
        print(err, file=sys.stderr)
    if code == 3:
        raise RuntimeError(
            f"inject hard-check failed for {fault}: cluster still healthy "
            f"(pod Ready + hosted HTTP 200). Agent will not start.\n{out[-1500:]}"
        )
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
    fault = str(payload.get("fault_family") or "")
    gym_meta = _gym_scenario_meta()
    if fault not in gym_meta or gym_meta[fault].get("set") != "gym":
        raise ValueError(f"refusing to export non-gym episode {fault!r} to SFT")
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


@lru_cache(maxsize=1)
def _gym_scenario_meta() -> dict[str, dict]:
    """Cached train-only catalog used to guard both attached and detached exports."""
    return load_scenarios("gym")[1]


def _fault_package_files(faults: list[str] | None = None) -> list[Path]:
    """Local .py files needed in the sandbox for the given scenarios (or full catalog).

    Always includes package scaffolding + utils. When ``faults`` is set, only those
    scenario modules are included — shards do not need the other ~100 inject files.
    """
    faults_root = ROOT / "faults"
    if not faults_root.is_dir():
        raise FileNotFoundError(faults_root)

    needed: list[Path] = []
    # Package roots + CLI entrypoints.
    for name in ("__init__.py", "cli.py", "__main__.py"):
        path = faults_root / name
        if path.is_file():
            needed.append(path)
    for catalog in ("eval", "gym", "cascading", "utils"):
        init = faults_root / catalog / "__init__.py"
        if init.is_file():
            needed.append(init)
    # Shared helpers (every inject imports these).
    utils_root = faults_root / "utils"
    if utils_root.is_dir():
        needed.extend(sorted(p for p in utils_root.rglob("*.py") if p.is_file()))

    if faults is None:
        for catalog in ("eval", "gym", "cascading"):
            cat = faults_root / catalog
            if not cat.is_dir():
                continue
            needed.extend(
                sorted(
                    p
                    for p in cat.glob("*.py")
                    if p.is_file() and not p.name.startswith("_")
                )
            )
    else:
        missing: list[str] = []
        pending: list[Path] = []
        for fid in faults:
            matches = list(faults_root.glob(f"**/{fid}.py"))
            if len(matches) != 1:
                missing.append(fid)
                continue
            pending.append(matches[0])
        if missing:
            raise FileNotFoundError(
                f"cannot map scenario id(s) to fault modules: {', '.join(missing)}"
            )
        # Pull in sibling modules imported as faults.eval.* / faults.gym.* /
        # faults.cascading.* so shard syncs do not ModuleNotFound on composition.
        import_re = re.compile(
            r"^\s*from\s+faults\.(eval|gym|cascading)\.([A-Za-z0-9_]+)\s+import\b",
            re.MULTILINE,
        )
        seen_mods: set[Path] = set()
        while pending:
            path = pending.pop()
            resolved = path.resolve()
            if resolved in seen_mods:
                continue
            seen_mods.add(resolved)
            needed.append(path)
            text = path.read_text(encoding="utf-8")
            for catalog, mod in import_re.findall(text):
                dep = faults_root / catalog / f"{mod}.py"
                if dep.is_file() and dep.resolve() not in seen_mods:
                    pending.append(dep)

    # De-dupe while keeping stable order.
    seen: set[Path] = set()
    unique: list[Path] = []
    for path in needed:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        unique.append(path)
    return unique


def _is_retryable_upload_error(exc: BaseException) -> bool:
    current: BaseException | None = exc
    while current is not None:
        if isinstance(current, (NetworkError, RemoteProtocolError, TimeoutException)):
            return True
        if "server disconnected without sending a response" in str(current).lower():
            return True
        current = current.__cause__
    return False


def _upload_agent_archive(sandbox, local_path: str, remote_path: str) -> None:
    attempts = 3
    for attempt in range(1, attempts + 1):
        try:
            sandbox.fs.upload_file(local_path, remote_path, timeout=45)
            return
        except Exception as exc:
            if attempt == attempts or not _is_retryable_upload_error(exc):
                raise
            delay = 2 ** attempt
            print(
                f"[daytona] Agent archive upload interrupted (attempt {attempt}/{attempts}). "
                f"Retrying in {delay}s.",
                file=sys.stderr,
                flush=True,
            )
            time.sleep(delay)


def sync_agent_scripts(sandbox, faults: list[str] | None = None) -> None:
    """Push latest host scripts + faults package into the sandbox (no full snapshot rebuild).

    When ``faults`` is provided (parallel shards / single-suite runs), only those
    scenario modules are uploaded — not the entire 140-file catalog.
    """
    mapping = {
        SNAPSHOT_DIR / "fault_generator.py": "fault_generator.py",
        SNAPSHOT_DIR / "sandbox_agent.py": "sandbox_agent.py",
        SNAPSHOT_DIR / "manifest_action.py": "manifest_action.py",
        SNAPSHOT_DIR / "suite_runner.py": "suite_runner.py",
        SNAPSHOT_DIR / "start_k8s.sh": "start_k8s.sh",
    }
    fault_files = _fault_package_files(faults)
    scope = (
        f"{len(faults)} scenario(s)"
        if faults is not None
        else "full catalog"
    )
    print(
        f"Syncing agent scripts + faults ({scope}, {len(fault_files)} .py) "
        f"into sandbox /opt/halo (single tarball) ..."
    )

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for local, arcname in mapping.items():
            if not local.is_file():
                raise FileNotFoundError(local)
            tar.add(local, arcname=arcname)
        for path in fault_files:
            rel = path.relative_to(ROOT).as_posix()
            tar.add(path, arcname=rel)
    payload = buf.getvalue()

    remote_tar = "/tmp/halo_sync.tgz"
    # Daytona upload_file expects a local path; write a temp archive once.
    with tempfile.NamedTemporaryFile(suffix=".tgz", delete=False) as tmp:
        tmp.write(payload)
        tmp_path = tmp.name
    try:
        _upload_agent_archive(sandbox, tmp_path, remote_tar)
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    code, out, err = _exec(
        sandbox,
        "mkdir -p /opt/halo && tar -xzf /tmp/halo_sync.tgz -C /opt/halo "
        "&& chmod +x /opt/halo/start_k8s.sh && rm -f /tmp/halo_sync.tgz",
        timeout=120,
    )
    if code != 0:
        raise RuntimeError(f"sandbox sync extract failed ({code}): {err or out}")
    print(
        f"  synced {len(mapping)} scripts + {len(fault_files)} fault files "
        f"({len(payload)} bytes compressed)"
    )


def run_one_fault_episode(sandbox, *, fault: str, agent_mode: str) -> dict:
    """Inject one scenario and run the agent once. Returns the episode payload."""
    scenario = SCENARIO_META[fault]
    if agent_mode == "teacher" and scenario.get("set") != "gym":
        raise SystemExit(f"teacher mode cannot collect holdout scenario {fault!r}")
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
    guard_teacher_faults(mode, suite_faults)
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
        try:
            sandbox = daytona.v0.create(params, timeout=180)
        except Exception as exc:  # noqa: BLE001
            from parallel_runner import is_infra_credit_error

            if is_infra_credit_error(exc):
                print(
                    f"Daytona credits/quota exhausted — cannot create sandbox.\n{exc}",
                    file=sys.stderr,
                )
                _write_suite_report(agent_mode, [], stopped=True)
                return
            raise
        print(f"Sandbox ready: id={getattr(sandbox, 'id', getattr(sandbox, 'name', 'unknown'))}")
        sync_agent_scripts(sandbox, faults=suite_faults)

        print("Starting k3s (node only; each episode re-applies baseline) ...")
        try:
            start_k8s_in_sandbox(sandbox)
        except RuntimeError as exc:
            raise SystemExit(str(exc)) from exc

        for fault in suite_faults:
            if STOP_FILE.exists():
                print(f"\nStop requested via {STOP_FILE.name}. Ending suite after completed episodes.")
                STOP_FILE.unlink(missing_ok=True)
                stopped = True
                break
            try:
                # run_one_fault_episode → _run_fault_phases → apply_baseline_in_sandbox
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
                        "credit_exhausted": bool(payload.get("credit_exhausted")),
                    }
                )
                if payload.get("credit_exhausted"):
                    print(
                        "\nLLM credits/quota exhausted — stopping suite gracefully "
                        "(remaining faults skipped).",
                        file=sys.stderr,
                    )
                    stopped = True
                    break
            except Exception as exc:  # noqa: BLE001 — continue remaining families
                print(f"[suite] {fault} failed: {exc}", file=sys.stderr)
                from parallel_runner import is_infra_credit_error

                credit_hit = is_infra_credit_error(exc) or "credit" in str(exc).lower()
                suite.append(
                    {
                        "fault_family": fault,
                        "difficulty": SCENARIO_META[fault]["difficulty"],
                        "success": False,
                        "reward": 0.0,
                        "error": str(exc),
                        "credit_exhausted": credit_hit,
                    }
                )
                if credit_hit:
                    print(
                        "\nCredits/quota error — stopping suite gracefully.",
                        file=sys.stderr,
                    )
                    stopped = True
                    break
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
    write_legacy_state: bool = True,
) -> dict:
    """Start the suite and return its state; optionally keep legacy shared state."""
    _, _, CreateSandboxFromSnapshotParams, Resources = import_daytona()
    agent_mode = "teacher" if mode == "3" else "baseline"
    suite_faults = list(faults)
    guard_teacher_faults(mode, suite_faults)
    if not suite_faults:
        raise SystemExit("no scenarios selected")
    env_vars = sandbox_env(values, fault_family=suite_faults[0], mode=mode)
    daytona = build_daytona_client(values)
    try:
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
        try:
            sandbox = daytona.v0.create(params, timeout=180)
        except Exception as exc:  # noqa: BLE001
            from parallel_runner import is_infra_credit_error

            if is_infra_credit_error(exc):
                raise SystemExit(
                    f"Daytona credits/quota exhausted — cannot create sandbox.\n{exc}"
                ) from exc
            raise
        sid = _sandbox_id(sandbox)
        print(f"Sandbox ready: id={sid}")
        setup_phase = "agent archive upload and extraction"
        try:
            sync_agent_scripts(sandbox, faults=suite_faults)
            setup_phase = "k3s startup"
            print("Starting k3s (node only; suite_runner applies baseline per fault) ...")
            start_k8s_in_sandbox(sandbox)
        except (Exception, KeyboardInterrupt) as exc:
            # The detached suite has not been started, so only this new sandbox can be rolled back.
            try:
                daytona.v0.delete(sandbox)
                cleanup = "The incomplete sandbox was deleted."
            except Exception as cleanup_exc:
                cleanup = f"Could not delete the incomplete sandbox: {cleanup_exc}"
            if isinstance(exc, KeyboardInterrupt):
                print(f"Sandbox {sid}: {cleanup}", file=sys.stderr)
                raise
            raise SystemExit(f"Sandbox {sid} failed during {setup_phase}: {exc}. {cleanup}") from exc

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
            "provider": values.get("PROVIDER", ""),
            "model": values.get("MODEL_NAME", ""),
            "verifier_recovery": env_vars.get("HALO_VERIFIER_RECOVERY", "1") != "0",
            "base_url": values.get("API_BASE_URL", ""),
            "reveal_fault": False,
            "started_at": time.time(),
            "auto_stop_interval": 0,
            "note": "Suite runs inside Daytona; closing the laptop is OK.",
        }
        if write_legacy_state:
            DETACH_STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")
        if write_legacy_state:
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
        else:
            print(
                "\nDetached suite is running in Daytona (survives laptop sleep/close).\n"
                f"  sandbox id: {sid} (state returned to the caller)"
            )
        return state
    finally:
        close = getattr(daytona, "close", None)
        if callable(close):
            try:
                close()
            except Exception as exc:  # noqa: BLE001
                print(f"daytona close warning: {exc}", file=sys.stderr)


def detached_status(
    values: dict[str, str],
    *,
    sandbox_id: str = "",
    state_override: dict | None = None,
    quiet: bool = False,
) -> dict:
    """Probe one detached sandbox. Returns a structured status dict."""
    state = dict(state_override) if state_override else _load_detach_state(sandbox_id)
    if sandbox_id:
        state["sandbox_id"] = sandbox_id
    sid = state["sandbox_id"]
    daytona = build_daytona_client(values)
    sandbox = _get_sandbox(daytona, sid)
    code, out, err = _exec_with_retry(
        sandbox,
        (
            "echo HALO_SANDBOX_ID=$(hostname); "
            "if [ -f /tmp/halo_suite/status.json ]; then echo '---status---'; cat /tmp/halo_suite/status.json; "
            "echo '---end-status---'; fi; "
            "if [ -f /tmp/halo_suite/report.json ]; then echo HALO_REPORT_READY=1; "
            "else echo HALO_REPORT_READY=0; fi; "
            "if [ -f /tmp/halo_suite/suite.pid ] && kill -0 \"$(cat /tmp/halo_suite/suite.pid)\" 2>/dev/null; "
            "then echo HALO_SUITE_RUNNING=1; else echo HALO_SUITE_RUNNING=0; fi; "
            "tail -n 20 /tmp/halo_suite/suite.log 2>/dev/null || tail -n 20 /tmp/halo_suite/nohup.out 2>/dev/null || true"
        ),
        timeout=60,
        label="detach-status",
    )
    if not quiet:
        print(out)
        if err:
            print(err, file=sys.stderr)
        if code != 0:
            raise SystemExit(f"status failed: exit {code}")

    suite_status: dict = {}
    if "---status---" in (out or ""):
        try:
            chunk = (out or "").split("---status---", 1)[1]
            chunk = chunk.split("---end-status---", 1)[0].strip()
            suite_status = json.loads(chunk)
        except (IndexError, json.JSONDecodeError):
            suite_status = {}

    running = "HALO_SUITE_RUNNING=1" in (out or "")
    report_ready = "HALO_REPORT_READY=1" in (out or "")
    phase = str(suite_status.get("state") or ("running" if running else ("done" if report_ready else "unknown")))
    assigned = state.get("faults") or []
    # Prefer live suite counters; fall back to assigned fault list for total/added.
    total = suite_status.get("total")
    if total is None:
        total = len(assigned)
    added = suite_status.get("added", total)
    return {
        "ok": code == 0,
        "exit_code": code,
        "sandbox_id": sid,
        "worker_id": state.get("worker_id"),
        "provider": state.get("provider", ""),
        "agent_mode": state.get("agent_mode")
        or ("teacher" if str(state.get("mode")) == "3" else "baseline"),
        "faults": assigned,
        "running": running,
        "report_ready": report_ready,
        "phase": phase,
        "completed": suite_status.get("completed"),
        "total": total,
        "added": added,
        "passed": suite_status.get("passed"),
        "failed": suite_status.get("failed"),
        "startup_failed": suite_status.get("startup_failed"),
        "current": suite_status.get("current"),
        "suite_status": suite_status,
        "error": (err or "").strip() if code != 0 else "",
    }


def detached_fetch(
    values: dict[str, str],
    *,
    sandbox_id: str = "",
    delete_sandbox: bool = False,
    state_override: dict | None = None,
    merge_sft: bool = True,
    out_dir: Path | None = None,
) -> Path:
    """Download suite artifacts from one detached sandbox onto the host.

    Returns the local output directory. When merge_sft=True and agent_mode is
    teacher, verified episodes (sft_candidate) are appended to sft/sft_traces.jsonl.
    """
    state = dict(state_override) if state_override else _load_detach_state(sandbox_id)
    if sandbox_id:
        state["sandbox_id"] = sandbox_id
    sid = state["sandbox_id"]
    mode = str(state.get("mode") or "")
    agent_mode = state.get("agent_mode") or ("teacher" if mode == "3" else "baseline")
    daytona = build_daytona_client(values)
    sandbox = _get_sandbox(daytona, sid)
    if out_dir is None:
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
        if merge_sft and agent_mode == "teacher":
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                continue
            append_sft_trace(payload)

    if delete_sandbox:
        print(f"Deleting sandbox {sid} ...")
        try:
            daytona.v0.delete(sandbox)
        except Exception as exc:  # noqa: BLE001
            print(f"sandbox delete warning: {exc}", file=sys.stderr)
        if not state_override:
            DETACH_STATE.unlink(missing_ok=True)
    print(f"Fetch complete → {out_dir}")
    return out_dir


def backup_detached_artifacts(
    values: dict[str, str],
    *,
    state_override: dict,
    out_dir: Path,
) -> dict[str, Any]:
    """Back up completed episodes and the bounded active episode snapshot.

    Invalid, absent, or stale downloads never replace a valid local artifact.
    """
    sid = str(state_override.get("sandbox_id") or "")
    faults = [str(fault) for fault in state_override.get("faults") or []]
    mode = str(state_override.get("mode") or "")
    agent_mode = state_override.get("agent_mode") or ("teacher" if mode == "3" else "baseline")
    if not sid or not faults:
        return backup_counts(errors=1)

    daytona = None
    try:
        daytona = build_daytona_client(values)
        sandbox = _get_sandbox(daytona, sid)
        return backup_worker_artifacts(
            sandbox, faults=faults, agent_mode=agent_mode, out_dir=out_dir, execute=_exec
        )
    except Exception:  # noqa: BLE001 - status polling should survive connection failures
        return backup_counts(errors=1)
    finally:
        close = getattr(daytona, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    print("Halo K8s Agent — Daytona + LLM providers + White Circle")
    print(f"Working directory: {ROOT}")

    apply_pilot_defaults(args)
    apply_full_split_defaults(args)
    apply_extra300_split_defaults(args)

    # .env-first: --yes or any provider/route flag skips interactive prompts.
    interactive = not (
        bool(getattr(args, "yes", False))
        or bool(args.openai)
        or bool(args.mistral)
        or bool(args.openrouter)
        or bool(args.route)
        or bool(args.api_key)
        or bool(args.model)
        or bool(args.base_url)
        or bool(args.smoke)
        or bool(args.pilot)
        or bool(args.full_split)
        or bool(getattr(args, "extra300_split", False))
        or bool(args.observe)
        or bool(args.tui)
    )

    if args.tui:
        from tui import main as tui_main

        return tui_main()

    if args.observe:
        from observe import main as observe_main

        obs_argv: list[str] = []
        if args.observe_live:
            obs_argv.append("--live")
        if args.observe_watch:
            obs_argv.extend(["--watch", str(args.observe_watch)])
        return observe_main(obs_argv)

    if args.smoke:
        from parallel_runner import run_provider_smoke

        # Non-interactive; need OpenAI + Mistral keys in .env
        load_or_prompt_env(interactive=False)
        summary = run_provider_smoke(delete=bool(args.delete_sandbox))
        print(json.dumps({k: summary[k] for k in summary if k != "workers"}, indent=2))
        return 0 if summary["failed"] == 0 else 1

    values = load_or_prompt_env(interactive=interactive)

    if args.status_parallel:
        from parallel_runner import status_all_parallel

        summary = status_all_parallel(values, workers=16)
        print(json.dumps({k: summary[k] for k in summary if k != "workers"}, indent=2))
        return 0 if summary["errors"] == 0 else 1
    if args.status:
        detached_status(values, sandbox_id=args.sandbox_id.strip())
        return 0
    if args.fetch_parallel:
        from parallel_runner import fetch_all_parallel

        summary = fetch_all_parallel(
            values,
            delete=args.delete_sandbox,
            workers=8,
            merge_sft=True,
        )
        print(json.dumps({k: summary[k] for k in summary if k != "workers"}, indent=2))
        return 0 if summary["failed"] == 0 else 1
    if args.fetch:
        detached_fetch(
            values,
            sandbox_id=args.sandbox_id.strip(),
            delete_sandbox=args.delete_sandbox,
        )
        return 0

    mode = args.mode or choose_mode()
    catalog = resolve_catalog(args, mode)
    guard_teacher_catalog(mode, catalog)
    if mode in {"2", "3"}:
        apply_catalog(catalog)
    faults = select_faults(args)
    pilot_n = getattr(args, "_pilot_count", None)
    if pilot_n:
        faults = faults[: int(pilot_n)]
        print(f"PILOT slice → {len(faults)} fault(s): {', '.join(faults)}")
    limit_n = int(getattr(args, "limit", 0) or 0)
    if limit_n > 0:
        faults = faults[:limit_n]
        print(f"LIMIT slice → {len(faults)} fault(s): {', '.join(faults)}")

    if mode == "1":
        if any((args.easy, args.mid, args.hard, args.insane, args.from_difficulty, args.only_difficulty)):
            print("Note: difficulty flags are ignored for snapshot build (mode 1).")
        build_snapshot()
        return 0
    if mode in {"2", "3"}:
        from host.providers import (
            MISTRAL_RECOMMENDED_MAX_PARALLEL,
            apply_provider_to_values,
            build_provider_jobs,
            read_dotenv,
        )

        dotenv = read_dotenv(ENV_PATH)
        if getattr(args, "_extra300_split", False):
            jobs = build_extra300_split_jobs(
                dotenv,
                total_sandboxes=int(args.parallel_sandboxes or EXTRA300_MAX_SANDBOXES),
            )
        elif getattr(args, "_full_split", False):
            jobs = build_full_split_jobs(dotenv)
        else:
            jobs = build_provider_jobs(args, dotenv=dotenv, faults=faults)
        for job in jobs:
            sb_note = (
                f" sandboxes={job['sandboxes']}"
                if job.get("sandboxes") is not None
                else ""
            )
            print(
                f"Provider={job['provider']} model={job['config'].model} "
                f"base={job['config'].base_url} faults[{job['from']}-{job['to']}]="
                f"{len(job['faults'])}{sb_note}"
            )

        parallel_n = int(args.parallel_sandboxes or 0)
        if getattr(args, "_full_split", False) and parallel_n > MISTRAL_RECOMMENDED_MAX_PARALLEL:
            print(
                f"Warning: --parallel-sandboxes={parallel_n} exceeds recommended "
                f"{MISTRAL_RECOMMENDED_MAX_PARALLEL} for Mistral DeepSeek (~22.22 RPS). "
                "Rate limits may throttle or fail requests.",
                file=sys.stderr,
            )

        # extra300 jobs carry per-provider sandbox counts totaling ≤30.
        use_parallel = parallel_n > 1 or any(
            int(j.get("sandboxes") or 0) > 1 for j in jobs
        )
        if use_parallel:
            from parallel_runner import run_parallel_suite

            if not args.detach:
                print(
                    "Attached parallel suite is not supported; use --detach "
                    "or: python parallel_runner.py --mode inject-validate --sandboxes N"
                )
                return 2
            multi_states = []
            for job in jobs:
                job_values = apply_provider_to_values(values, job["config"])
                job_sb = int(job.get("sandboxes") or parallel_n or 1)
                chunk = job.get("chunk_size")
                state = run_parallel_suite(
                    catalog=catalog,
                    sandboxes=job_sb,
                    mode=mode,
                    faults=job["faults"],
                    values=job_values,
                    provider=job["provider"],
                    chunk_size=int(chunk) if chunk is not None else None,
                )
                multi_states.append(state)
            (ROOT / "last_provider_routes.json").write_text(
                json.dumps(multi_states, indent=2, default=str),
                encoding="utf-8",
            )
            return 0

        # One or more provider ranges (sequential detach / attached suites).
        for job in jobs:
            job_values = apply_provider_to_values(values, job["config"])
            if args.detach:
                run_detached_suite(job_values, mode=mode, faults=job["faults"])
            else:
                run_sandbox_suite(job_values, mode=mode, faults=job["faults"])
        return 0
    return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        raise SystemExit(130)
