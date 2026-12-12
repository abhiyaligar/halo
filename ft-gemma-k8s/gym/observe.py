#!/usr/bin/env python3
"""CLI observability for Halo gym runs (smoke, parallel detach, SFT, budgets).

Examples:
  python observe.py
  python observe.py --live
  python observe.py --watch 30
  python observe.py --json
  python setup_and_run.py --observe --observe-live
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
SFT_TRACES = PROJECT / "sft" / "sft_traces.jsonl"
DETACHED_DIR = ROOT / "detached_parallel"
REPORT_DIR = ROOT / "parallel_reports"

# Default credit ceilings (override via observe_budgets.json or flags).
DEFAULT_BUDGETS = {
    "openai_usd": 100.0,
    "mistral_usd": 100.0,
    "daytona_usd": 300.0,
    "whitecircle_usd": 500.0,
}

# Rough $/episode planning numbers for remaining-budget hints (detailed traces).
EST_USD_PER_EP = {
    "openai": 3.0,  # hard teacher ~$2.5–$4
    "mistral": 0.3,  # mid/hard DeepSeek-class
}


def _read_json(path: Path) -> Any | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"_error": f"invalid json: {path.name}"}


def _mtime(path: Path) -> str:
    if not path.is_file():
        return "-"
    ts = path.stat().st_mtime
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def _count_jsonl(path: Path) -> int:
    if not path.is_file():
        return 0
    n = 0
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                n += 1
    return n


def _sft_stats() -> dict[str, Any]:
    path = SFT_TRACES
    if not path.is_file():
        return {"path": str(path), "lines": 0, "by_model": {}, "by_difficulty": {}}
    by_model: dict[str, int] = {}
    by_diff: dict[str, int] = {}
    lines = 0
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            lines += 1
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            model = str(row.get("model") or "unknown")
            diff = str(row.get("difficulty") or "unknown")
            by_model[model] = by_model.get(model, 0) + 1
            by_diff[diff] = by_diff.get(diff, 0) + 1
    return {
        "path": str(path),
        "lines": lines,
        "mtime": _mtime(path),
        "by_model": by_model,
        "by_difficulty": by_diff,
    }


def _sandbox_states() -> list[dict[str, Any]]:
    from parallel_runner import load_parallel_detach_states

    try:
        return load_parallel_detach_states()
    except SystemExit:
        single = _read_json(ROOT / "last_detach.json")
        if isinstance(single, dict) and single.get("sandbox_id"):
            return [single]
        return []


def _episode_dirs() -> dict[str, Any]:
    if not DETACHED_DIR.is_dir():
        return {"dirs": 0, "episodes": 0}
    dirs = [p for p in DETACHED_DIR.iterdir() if p.is_dir()]
    episodes = 0
    for d in dirs:
        episodes += len(list(d.glob("episode_*.json")))
    return {"dirs": len(dirs), "episodes": episodes, "root": str(DETACHED_DIR)}


def _classify_disk_episode(row: dict[str, Any]) -> str:
    if row.get("success") or row.get("sft_candidate"):
        return "passed"
    outcome = str(row.get("outcome") or "").lower()
    if outcome in {"passed", "failed", "startup_failed"}:
        return outcome
    agent_touched = any(k in row for k in ("turns", "verifier", "session_id"))
    if not agent_touched and not row.get("skipped"):
        return "startup_failed"
    return "failed"


def _disk_episode_counters(assigned_total: int = 0) -> dict[str, int]:
    """Aggregate Passed/Failed/Startup Failed from fetched episode JSON on disk."""
    counters = {
        "passed": 0,
        "failed": 0,
        "startup_failed": 0,
        "completed": 0,
        "added": max(0, int(assigned_total or 0)),
        "total": max(0, int(assigned_total or 0)),
    }
    if not DETACHED_DIR.is_dir():
        return counters
    for path in DETACHED_DIR.glob("**/episode_*.json"):
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(row, dict):
            continue
        counters["completed"] += 1
        kind = _classify_disk_episode(row)
        counters[kind] = counters.get(kind, 0) + 1
    # Prefer assigned planned total; never show total < completed on disk.
    if counters["total"] <= 0:
        counters["total"] = counters["completed"]
    else:
        counters["total"] = max(counters["total"], counters["completed"])
    counters["added"] = max(counters["added"], counters["total"])
    return counters


def _assigned_fault_total(states: list[dict[str, Any]], parallel: Any) -> int:
    n = 0
    for st in states:
        if isinstance(st, dict):
            n += len(st.get("faults") or [])
    if n > 0:
        return n
    if isinstance(parallel, dict):
        for st in parallel.get("states") or []:
            if isinstance(st, dict):
                n += len(st.get("faults") or [])
    return n


def _episode_counters_from_sources(
    *,
    live_status: dict[str, Any] | None,
    status_summary: Any,
    states: list[dict[str, Any]],
    parallel: Any,
) -> dict[str, Any]:
    assigned = _assigned_fault_total(states, parallel)
    live_eps = None
    if isinstance(live_status, dict) and isinstance(live_status.get("episodes"), dict):
        live_eps = live_status["episodes"]
    elif isinstance(status_summary, dict) and isinstance(status_summary.get("episodes"), dict):
        live_eps = status_summary["episodes"]

    if isinstance(live_eps, dict) and (
        live_eps.get("completed")
        or live_eps.get("passed")
        or live_eps.get("failed")
        or live_eps.get("startup_failed")
        or live_eps.get("total")
    ):
        completed = int(live_eps.get("completed") or 0)
        total = int(live_eps.get("total") or assigned or 0)
        total = max(total, completed, assigned)
        added = max(int(live_eps.get("added") or 0), total, assigned)
        return {
            "source": "live" if isinstance(live_status, dict) and live_status.get("episodes") else "status_summary",
            "passed": int(live_eps.get("passed") or 0),
            "failed": int(live_eps.get("failed") or 0),
            "startup_failed": int(live_eps.get("startup_failed") or 0),
            "completed": completed,
            "added": added,
            "total": total,
        }

    disk = _disk_episode_counters(assigned)
    disk["source"] = "disk"
    return disk


def load_budgets(path: Path | None = None) -> dict[str, float]:
    budgets = dict(DEFAULT_BUDGETS)
    cfg = path or (ROOT / "observe_budgets.json")
    raw = _read_json(cfg)
    if isinstance(raw, dict):
        for k, v in raw.items():
            try:
                budgets[str(k)] = float(v)
            except (TypeError, ValueError):
                continue
    return budgets


def collect_snapshot(*, live: bool = False, values: dict[str, str] | None = None) -> dict[str, Any]:
    smoke = _read_json(ROOT / "last_smoke.json")
    parallel = _read_json(ROOT / "last_parallel_detach.json")
    routes = _read_json(ROOT / "last_provider_routes.json")
    detach = _read_json(ROOT / "last_detach.json")
    status = _read_json(DETACHED_DIR / "STATUS_SUMMARY.json")
    fetch = _read_json(DETACHED_DIR / "FETCH_SUMMARY.json")
    smoke_report = _read_json(REPORT_DIR / "smoke_openai_mistral.json")

    states = []
    try:
        states = _sandbox_states()
    except Exception as exc:  # noqa: BLE001
        states = [{"_error": str(exc)}]

    live_status = None
    live_error = None
    if live:
        import setup_and_run as host
        from parallel_runner import status_all_parallel

        vals = values or host.load_or_prompt_env(interactive=False)
        try:
            if not states or (len(states) == 1 and states[0].get("_error")):
                live_error = "no tracked sandboxes to probe (run --pilot/--smoke/--detach first)"
            else:
                live_status = status_all_parallel(vals, workers=16)
        except SystemExit as exc:
            live_error = str(exc) or "status probe aborted (no detach state)"
        except Exception as exc:  # noqa: BLE001
            live_error = str(exc)

    sft = _sft_stats()
    budgets = load_budgets()

    # Heuristic spend so far from assigned faults × planning $/ep (not live billing).
    # Prefer provider field; fall back to model id heuristics for older state files.
    est_openai = 0.0
    est_mistral = 0.0
    for st in states:
        if not isinstance(st, dict):
            continue
        n = len(st.get("faults") or [])
        if n <= 0:
            continue
        prov = str(st.get("provider") or "").lower()
        model = str(st.get("model") or "").lower()
        if not prov:
            if "mistral" in model or "deepseek" in model:
                prov = "mistral"
            elif model:
                prov = "openai"
        if prov == "openai":
            est_openai += n * EST_USD_PER_EP["openai"]
        elif prov == "mistral":
            est_mistral += n * EST_USD_PER_EP["mistral"]

    snapshot = {
        "generated_at": datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"),
        "files": {
            "last_smoke": _mtime(ROOT / "last_smoke.json"),
            "last_parallel_detach": _mtime(ROOT / "last_parallel_detach.json"),
            "last_provider_routes": _mtime(ROOT / "last_provider_routes.json"),
            "last_detach": _mtime(ROOT / "last_detach.json"),
            "status_summary": _mtime(DETACHED_DIR / "STATUS_SUMMARY.json"),
            "fetch_summary": _mtime(DETACHED_DIR / "FETCH_SUMMARY.json"),
            "sft_traces": _mtime(SFT_TRACES),
        },
        "smoke": {
            "passed": (smoke or smoke_report or {}).get("passed") if isinstance(smoke or smoke_report, dict) else None,
            "failed": (smoke or smoke_report or {}).get("failed") if isinstance(smoke or smoke_report, dict) else None,
            "raw": smoke or smoke_report,
        },
        "detach": {
            "sandbox_count": len([s for s in states if isinstance(s, dict) and s.get("sandbox_id")]),
            "states": [
                {
                    "worker_id": s.get("worker_id"),
                    "sandbox_id": (s.get("sandbox_id") or "")[:12],
                    "provider": s.get("provider"),
                    "model": s.get("model"),
                    "faults": len(s.get("faults") or []),
                    "first_fault": (s.get("faults") or [None])[0],
                    "mode": s.get("mode") or s.get("agent_mode"),
                }
                for s in states
                if isinstance(s, dict) and s.get("sandbox_id")
            ],
            "parallel_meta": {
                "sandboxes": (parallel or {}).get("sandboxes") if isinstance(parallel, dict) else None,
                "provider": (parallel or {}).get("provider") if isinstance(parallel, dict) else None,
                "mode": (parallel or {}).get("mode") if isinstance(parallel, dict) else None,
            }
            if parallel
            else None,
            "routes_jobs": len(routes) if isinstance(routes, list) else (1 if routes else 0),
            "single": {
                "sandbox_id": (detach or {}).get("sandbox_id", "")[:12] if isinstance(detach, dict) else None,
                "faults": len((detach or {}).get("faults") or []) if isinstance(detach, dict) else 0,
                "agent_mode": (detach or {}).get("agent_mode") if isinstance(detach, dict) else None,
            },
        },
        "status_summary": status,
        "live_status": (
            {
                "done": live_status.get("done"),
                "running": live_status.get("running"),
                "errors": live_status.get("errors"),
                "gone": live_status.get("gone"),
                "sandboxes": live_status.get("sandboxes"),
                "episodes": live_status.get("episodes"),
            }
            if isinstance(live_status, dict)
            else ({"error": live_error} if live_error else None)
        ),
        "fetch_summary": fetch,
        "episodes_on_disk": _episode_dirs(),
        "episode_counters": _episode_counters_from_sources(
            live_status=live_status if isinstance(live_status, dict) else None,
            status_summary=status,
            states=states if isinstance(states, list) else [],
            parallel=parallel,
        ),
        "sft": sft,
        "budgets_usd": budgets,
        "estimated_spend_usd": {
            "openai": round(est_openai, 2),
            "mistral": round(est_mistral, 2),
            "note": (
                "Heuristic from assigned faults × planning $/ep "
                f"(openai≈${EST_USD_PER_EP['openai']}, mistral≈${EST_USD_PER_EP['mistral']}). "
                "Not live provider billing."
            ),
        },
        "budget_remaining_usd": {
            "openai": round(budgets["openai_usd"] - est_openai, 2),
            "mistral": round(budgets["mistral_usd"] - est_mistral, 2),
            "daytona": budgets["daytona_usd"],
            "whitecircle": budgets["whitecircle_usd"],
        },
    }
    return snapshot


def _print_counter_corner(counters: dict[str, Any] | None) -> None:
    """Top-right style episode counter box (Passed / Failed / Startup Failed / Total)."""
    c = counters or {}
    passed = int(c.get("passed") or 0)
    failed = int(c.get("failed") or 0)
    startup = int(c.get("startup_failed") or 0)
    completed = int(c.get("completed") or 0)
    added = int(c.get("added") or c.get("total") or 0)
    total = int(c.get("total") or added or 0)
    src = str(c.get("source") or "-")
    width = 28
    lines = [
        "┌" + "─" * width + "┐",
        f"│{'EPISODES':^{width}}│",
        f"│ Passed          {passed:>8} │",
        f"│ Failed          {failed:>8} │",
        f"│ Startup Failed  {startup:>8} │",
        f"│ Completed       {completed:>8} │",
        f"│ Added / Total {added:>4}/{total:<4} │",
        f"│ src={src:<22}│",
        "└" + "─" * width + "┘",
    ]
    # Place the box on the right by printing a spacer + box as its own block.
    pad = " " * 42
    print()
    for line in lines:
        print(f"{pad}{line}")


def _print_table(snapshot: dict[str, Any]) -> None:
    print("=" * 72)
    print(f"Halo observe  @ {snapshot['generated_at']}")
    print("=" * 72)
    _print_counter_corner(snapshot.get("episode_counters"))

    smoke = snapshot.get("smoke") or {}
    print("\n[smoke]")
    if smoke.get("passed") is None and not smoke.get("raw"):
        print("  (no last_smoke.json yet)")
    else:
        print(f"  passed={smoke.get('passed')} failed={smoke.get('failed')}  mtime={snapshot['files']['last_smoke']}")

    det = snapshot.get("detach") or {}
    print("\n[sandboxes]")
    print(f"  tracked={det.get('sandbox_count', 0)}  routes_jobs={det.get('routes_jobs', 0)}")
    rows = det.get("states") or []
    if not rows:
        print("  (no parallel/single detach state)")
    else:
        print(f"  {'w':>3}  {'sandbox':12}  {'prov':8}  {'faults':>6}  first")
        for r in rows[:40]:
            print(
                f"  {str(r.get('worker_id') if r.get('worker_id') is not None else '-'):>3}  "
                f"{str(r.get('sandbox_id') or '-'):12}  "
                f"{str(r.get('provider') or '-'):8}  "
                f"{r.get('faults', 0):>6}  "
                f"{r.get('first_fault') or '-'}"
            )
        if len(rows) > 40:
            print(f"  … +{len(rows) - 40} more")

    live = snapshot.get("live_status")
    st = snapshot.get("status_summary")
    eps = snapshot.get("episode_counters") or {}
    print("\n[progress]")
    print(
        f"  episodes  passed={eps.get('passed', 0)} failed={eps.get('failed', 0)} "
        f"startup_failed={eps.get('startup_failed', 0)} "
        f"completed={eps.get('completed', 0)}/{eps.get('total', 0)} "
        f"added={eps.get('added', 0)}  ({eps.get('source', '-')})"
    )
    if isinstance(live, dict) and live.get("error"):
        print(f"  LIVE error: {live.get('error')}")
    elif isinstance(live, dict) and "done" in live:
        gone_bit = f" gone={live.get('gone')}" if live.get("gone") else ""
        print(
            f"  LIVE sandboxes done={live.get('done')} running={live.get('running')} "
            f"errors={live.get('errors')}{gone_bit} total={live.get('sandboxes')}"
        )
    elif isinstance(st, dict):
        gone_bit = f" gone={st.get('gone')}" if st.get("gone") else ""
        print(
            f"  last STATUS_SUMMARY done={st.get('done')} running={st.get('running')} "
            f"errors={st.get('errors')}{gone_bit} total={st.get('sandboxes')}  "
            f"mtime={snapshot['files']['status_summary']}"
        )
    else:
        print("  (no status yet — run: python setup_and_run.py --yes --status-parallel)")

    fetch = snapshot.get("fetch_summary")
    eps = snapshot.get("episodes_on_disk") or {}
    print("\n[artifacts]")
    print(f"  detached episode dirs={eps.get('dirs', 0)} files={eps.get('episodes', 0)}")
    if isinstance(fetch, dict):
        gone_bit = f" gone={fetch.get('gone')}" if fetch.get("gone") else ""
        print(
            f"  last fetch ok={fetch.get('ok')} failed={fetch.get('failed')}"
            f"{gone_bit} episodes={fetch.get('episodes')}  "
            f"mtime={snapshot['files']['fetch_summary']}"
        )

    sft = snapshot.get("sft") or {}
    print("\n[sft]")
    print(f"  traces={sft.get('lines', 0)}  file={sft.get('path')}")
    if sft.get("by_difficulty"):
        print(f"  by_difficulty={sft.get('by_difficulty')}")
    if sft.get("by_model"):
        print(f"  by_model={sft.get('by_model')}")

    bud = snapshot.get("budgets_usd") or {}
    est = snapshot.get("estimated_spend_usd") or {}
    rem = snapshot.get("budget_remaining_usd") or {}
    print("\n[budgets USD]  (planning estimate — confirm in provider dashboards)")
    print(
        f"  OpenAI    budget={bud.get('openai_usd')}  est_spend={est.get('openai')}  "
        f"remaining≈{rem.get('openai')}"
    )
    print(
        f"  Mistral   budget={bud.get('mistral_usd')}  est_spend={est.get('mistral')}  "
        f"remaining≈{rem.get('mistral')}"
    )
    print(f"  Daytona   budget={bud.get('daytona_usd')}  (tear down sandboxes after fetch)")
    print(f"  WhiteCircle budget={bud.get('whitecircle_usd')}")
    print(f"  note: {est.get('note')}")
    print()


def write_observe_budgets_example() -> Path:
    path = ROOT / "observe_budgets.json"
    if path.is_file():
        return path
    path.write_text(json.dumps(DEFAULT_BUDGETS, indent=2) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live", action="store_true", help="Probe all tracked Daytona sandboxes now")
    p.add_argument(
        "--watch",
        nargs="?",
        const=15,
        type=int,
        default=0,
        metavar="SEC",
        help="Refresh every SEC seconds (default 15 if flag set; implies --live)",
    )
    p.add_argument("--json", action="store_true", help="Print machine-readable JSON snapshot")
    p.add_argument(
        "--write-budgets",
        action="store_true",
        help="Create observe_budgets.json with default credit ceilings if missing",
    )
    args = p.parse_args(argv)

    if args.write_budgets:
        path = write_observe_budgets_example()
        print(f"Wrote {path}")

    watch = max(0, int(args.watch or 0))
    live = bool(args.live or watch)

    values = None
    if live:
        import setup_and_run as host

        values = host.load_or_prompt_env(interactive=False)

    while True:
        snap = collect_snapshot(live=live, values=values)
        if args.json:
            # Drop bulky live worker lists for default JSON; keep summary fields.
            out = dict(snap)
            if isinstance(out.get("status_summary"), dict):
                out["status_summary"] = {
                    k: out["status_summary"][k]
                    for k in out["status_summary"]
                    if k != "workers"
                }
            print(json.dumps(out, indent=2))
        else:
            if watch:
                print("\033[2J\033[H", end="")  # clear screen
            _print_table(snap)
            out_path = DETACHED_DIR / "OBSERVE_SNAPSHOT.json"
            DETACHED_DIR.mkdir(parents=True, exist_ok=True)
            slim = dict(snap)
            if isinstance(slim.get("status_summary"), dict):
                slim["status_summary"] = {
                    k: slim["status_summary"][k]
                    for k in slim["status_summary"]
                    if k != "workers"
                }
            out_path.write_text(json.dumps(slim, indent=2), encoding="utf-8")
            print(f"Wrote {out_path}")

        if not watch:
            break
        time.sleep(watch)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
