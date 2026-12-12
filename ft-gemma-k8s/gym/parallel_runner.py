#!/usr/bin/env python3
"""Parallel Daytona sandboxes with disjoint fault shards.

Ensures sandbox i never runs the same fault list as sandbox j (round-robin shard).
Supports:
  - inject-validate: baseline → inject → assert broken (no LLM)
  - suite: run teacher/baseline episodes per shard

Example (100 sandboxes over gym catalog):
  python parallel_runner.py --catalog gym --sandboxes 100 --mode inject-validate

Validate with 10 sandboxes (default for CI-style check):
  python parallel_runner.py --catalog gym --sandboxes 10 --mode inject-validate
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import setup_and_run as host  # noqa: E402

REPORT_DIR = ROOT / "parallel_reports"
PARALLEL_DETACH_STATE = ROOT / "last_parallel_detach.json"
PROVIDER_ROUTES_STATE = ROOT / "last_provider_routes.json"
FETCH_ROOT = ROOT / "detached_parallel"
PRINT_LOCK = threading.Lock()


def log(msg: str) -> None:
    with PRINT_LOCK:
        print(msg, flush=True)


def is_infra_credit_error(exc: BaseException) -> bool:
    """Daytona / cloud credit failures (host-side create)."""
    text = str(exc).lower()
    needles = (
        "insufficient",
        "quota",
        "credit",
        "billing",
        "payment required",
        "402",
        "out of credits",
        "balance",
        "spend limit",
        "unauthorized: payment",
    )
    return any(n in text for n in needles)


def is_sandbox_gone(exc_or_msg: BaseException | str) -> bool:
    """True when Daytona no longer has the sandbox (deleted / expired) — not a real failure."""
    text = str(exc_or_msg).lower()
    if "not found" not in text and "404" not in text:
        return False
    return any(
        n in text
        for n in (
            "sandbox",
            "daytonanotfound",
            "statuscode\":404",
            "status code: 404",
        )
    )


def prune_gone_sandbox_ids(gone_ids: set[str]) -> list[str]:
    """Drop deleted sandbox ids from host detach state files. Returns paths touched."""
    if not gone_ids:
        return []
    touched: list[str] = []

    def _filter_states(items: list[Any]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for st in items:
            if not isinstance(st, dict):
                continue
            sid = str(st.get("sandbox_id") or "")
            if sid and sid in gone_ids:
                continue
            out.append(st)
        return out

    def _rewrite(path: Path) -> None:
        if not path.is_file():
            return
        raw = json.loads(path.read_text(encoding="utf-8"))
        changed = False
        if isinstance(raw, list):
            new_list: list[Any] = []
            for blob in raw:
                if isinstance(blob, dict) and "states" in blob:
                    before = list(blob.get("states") or [])
                    after = _filter_states(before)
                    if len(after) != len(before):
                        changed = True
                    blob = dict(blob)
                    blob["states"] = after
                    blob["sandboxes"] = len(after)
                    if after:
                        new_list.append(blob)
                    else:
                        changed = True
                elif isinstance(blob, dict) and blob.get("sandbox_id"):
                    if str(blob.get("sandbox_id")) in gone_ids:
                        changed = True
                        continue
                    new_list.append(blob)
                else:
                    new_list.append(blob)
            if changed:
                if new_list:
                    path.write_text(json.dumps(new_list, indent=2), encoding="utf-8")
                else:
                    path.unlink(missing_ok=True)
                touched.append(str(path))
        elif isinstance(raw, dict):
            if "states" in raw:
                before = list(raw.get("states") or [])
                after = _filter_states(before)
                if len(after) != len(before):
                    raw = dict(raw)
                    raw["states"] = after
                    raw["sandboxes"] = len(after)
                    changed = True
                    if after:
                        path.write_text(json.dumps(raw, indent=2), encoding="utf-8")
                    else:
                        path.unlink(missing_ok=True)
            elif raw.get("sandbox_id") and str(raw.get("sandbox_id")) in gone_ids:
                path.unlink(missing_ok=True)
                changed = True
            if changed:
                touched.append(str(path))

    for p in (PARALLEL_DETACH_STATE, PROVIDER_ROUTES_STATE, host.DETACH_STATE):
        try:
            _rewrite(p)
        except (OSError, json.JSONDecodeError, TypeError) as exc:
            log(f"[prune] skip {p.name}: {exc}")
    return touched


def load_parallel_detach_states(path: Path | None = None) -> list[dict[str, Any]]:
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
                host.DETACH_STATE,  # single-sandbox --pilot / --detach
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

    if not states:
        raise SystemExit(
            f"No detach state found. Expected {PARALLEL_DETACH_STATE.name}, "
            f"{PROVIDER_ROUTES_STATE.name}, or {host.DETACH_STATE.name} after --detach/--pilot/--smoke."
        )
    return states


def status_all_parallel(
    values: dict[str, str],
    *,
    workers: int = 16,
    state_path: Path | None = None,
) -> dict[str, Any]:
    """Probe status of every detached parallel sandbox.

    Writes gym/detached_parallel/STATUS_SUMMARY.json and prints a compact table.
    """
    states = load_parallel_detach_states(state_path)
    FETCH_ROOT.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []

    def _one(st: dict[str, Any]) -> dict[str, Any]:
        sid = st["sandbox_id"]
        try:
            row = host.detached_status(
                values,
                sandbox_id=sid,
                state_override=st,
                quiet=True,
            )
        except Exception as exc:  # noqa: BLE001
            if is_sandbox_gone(exc):
                row = {
                    "ok": True,
                    "sandbox_id": sid,
                    "worker_id": st.get("worker_id"),
                    "provider": st.get("provider", ""),
                    "faults": st.get("faults") or [],
                    "mode": st.get("mode") or st.get("agent_mode"),
                    "running": False,
                    "report_ready": False,
                    "phase": "gone",
                    "gone": True,
                    "error": "",
                    "note": "sandbox deleted or expired on Daytona",
                }
            else:
                row = {
                    "ok": False,
                    "sandbox_id": sid,
                    "worker_id": st.get("worker_id"),
                    "provider": st.get("provider", ""),
                    "faults": st.get("faults") or [],
                    "running": False,
                    "report_ready": False,
                    "phase": "error",
                    "error": str(exc),
                }
        return row

    log(f"[status] probing {len(states)} sandboxes (workers={workers})")
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futs = [pool.submit(_one, st) for st in states]
        for fut in as_completed(futs):
            results.append(fut.result())

    results.sort(
        key=lambda r: (
            r.get("worker_id") if r.get("worker_id") is not None else 10**9,
            r.get("sandbox_id", ""),
        )
    )

    gone_ids = {
        str(r.get("sandbox_id"))
        for r in results
        if r.get("phase") == "gone" or r.get("gone")
    }
    pruned = prune_gone_sandbox_ids(gone_ids)
    if pruned:
        log(f"[status] pruned {len(gone_ids)} gone sandbox(es) from: {', '.join(Path(p).name for p in pruned)}")

    # Drop gone rows from the live view so progress isn't polluted by deleted smoke.
    active = [r for r in results if r.get("phase") != "gone" and not r.get("gone")]
    done = sum(1 for r in active if r.get("phase") == "done" or r.get("report_ready"))
    running = sum(1 for r in active if r.get("running") or r.get("phase") == "running")
    errors = sum(1 for r in active if (not r.get("ok")) or r.get("phase") == "error")

    def _sum_int(key: str) -> int:
        return sum(int(r[key]) for r in active if r.get(key) is not None)

    # Episode outcome counters (from suite status.json when present).
    ep_passed = _sum_int("passed")
    ep_failed = _sum_int("failed")
    ep_startup = _sum_int("startup_failed")
    ep_completed = _sum_int("completed")
    ep_total = _sum_int("total")
    if ep_total <= 0:
        ep_total = sum(len(r.get("faults") or []) for r in active)
    ep_added = _sum_int("added") or ep_total

    summary = {
        "sandboxes": len(active),
        "done": done,
        "running": running,
        "errors": errors,
        "gone": len(gone_ids),
        "gone_pruned": bool(pruned),
        "unknown": len(active) - done - running - errors,
        "episodes": {
            "passed": ep_passed,
            "failed": ep_failed,
            "startup_failed": ep_startup,
            "completed": ep_completed,
            "added": ep_added,
            "total": ep_total,
        },
        "workers": active,
        "gone_workers": [r for r in results if r.get("phase") == "gone" or r.get("gone")],
    }
    path = FETCH_ROOT / "STATUS_SUMMARY.json"
    path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Compact console table
    log(
        f"{'w':>4}  {'sandbox':10}  {'phase':8}  {'done':>9}  {'cur':24}  provider"
    )
    for r in active:
        wid = r.get("worker_id")
        wid_s = f"{wid}" if wid is not None else "-"
        completed = r.get("completed")
        total = r.get("total")
        prog = (
            f"{completed}/{total}"
            if completed is not None and total is not None
            else "-"
        )
        cur = str(r.get("current") or "")[:24] or "-"
        log(
            f"{wid_s:>4}  {str(r.get('sandbox_id', ''))[:8]:10}  "
            f"{str(r.get('phase') or '?'):8}  {prog:>9}  {cur:24}  "
            f"{r.get('provider') or '-'}"
        )
    if gone_ids:
        log(f"[status] gone (deleted, ignored)={len(gone_ids)}")
    log(
        f"[status] done={done} running={running} errors={errors} "
        f"gone={len(gone_ids)} total_active={len(active)} → {path}"
    )
    log(
        f"[episodes] passed={ep_passed} failed={ep_failed} "
        f"startup_failed={ep_startup} completed={ep_completed}/{ep_total} "
        f"(added={ep_added})"
    )
    return summary


def fetch_all_parallel(
    values: dict[str, str],
    *,
    delete: bool = False,
    workers: int = 8,
    state_path: Path | None = None,
    merge_sft: bool = True,
) -> dict[str, Any]:
    """Fetch every detached parallel sandbox onto the host at once.

    Layout:
      gym/detached_parallel/<sandbox8>/episode_*.json
      gym/detached_parallel/FETCH_SUMMARY.json
      ft-gemma-k8s/sft/sft_traces.jsonl   (teacher sft_candidate rows, if merge_sft)
    """
    states = load_parallel_detach_states(state_path)
    FETCH_ROOT.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []

    def _one(st: dict[str, Any]) -> dict[str, Any]:
        sid = st["sandbox_id"]
        worker_id = st.get("worker_id", -1)
        out = FETCH_ROOT / f"w{worker_id:03d}_{sid[:8]}"
        row: dict[str, Any] = {
            "worker_id": worker_id,
            "sandbox_id": sid,
            "provider": st.get("provider", ""),
            "faults": st.get("faults") or [],
            "out_dir": str(out),
        }
        try:
            host.detached_fetch(
                values,
                sandbox_id=sid,
                delete_sandbox=delete,
                state_override=st,
                merge_sft=merge_sft,
                out_dir=out,
            )
            episodes = list(out.glob("episode_*.json"))
            row["episodes"] = len(episodes)
            row["ok"] = True
        except Exception as exc:  # noqa: BLE001
            if is_sandbox_gone(exc):
                row["ok"] = True
                row["gone"] = True
                row["phase"] = "gone"
                row["episodes"] = len(list(out.glob("episode_*.json")))
                row["note"] = "sandbox already deleted/expired — not counted as fetch failure"
                log(f"[fetch] GONE sandbox={sid[:8]} (ignored)")
            else:
                row["ok"] = False
                row["error"] = str(exc)
                row["trace"] = traceback.format_exc()[-1500:]
                log(f"[fetch] FAIL sandbox={sid[:8]}: {exc}")
        return row

    log(f"[fetch] pulling {len(states)} sandboxes → {FETCH_ROOT} (workers={workers})")
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futs = [pool.submit(_one, st) for st in states]
        for fut in as_completed(futs):
            results.append(fut.result())

    results.sort(key=lambda r: (r.get("worker_id", 0), r.get("sandbox_id", "")))
    gone_ids = {str(r.get("sandbox_id")) for r in results if r.get("gone")}
    if gone_ids:
        prune_gone_sandbox_ids(gone_ids)
    failed = sum(1 for r in results if not r.get("ok") and not r.get("gone"))
    summary = {
        "sandboxes": len(results),
        "ok": sum(1 for r in results if r.get("ok") and not r.get("gone")),
        "gone": len(gone_ids),
        "failed": failed,
        "episodes": sum(int(r.get("episodes") or 0) for r in results),
        "out_root": str(FETCH_ROOT),
        "sft_traces": str(host.SFT_TRACES),
        "merge_sft": merge_sft,
        "deleted": delete,
        "workers": results,
    }
    summary_path = FETCH_ROOT / "FETCH_SUMMARY.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    log(
        f"[fetch] done ok={summary['ok']} gone={summary['gone']} "
        f"failed={summary['failed']} episodes={summary['episodes']} "
        f"summary={summary_path}"
    )
    if merge_sft:
        log(f"[fetch] SFT candidates appended to {host.SFT_TRACES}")
    return summary


def shard_faults(faults: list[str], n: int) -> list[list[str]]:
    """Round-robin shard so each sandbox gets a unique disjoint subset."""
    n = max(1, int(n))
    shards: list[list[str]] = [[] for _ in range(n)]
    for i, fault in enumerate(faults):
        shards[i % n].append(fault)
    return [s for s in shards if s]


def shard_faults_chunks(
    faults: list[str],
    *,
    chunk_size: int = 10,
    sandboxes: int | None = None,
) -> list[list[str]]:
    """Contiguous chunks: each sandbox runs chunk_size distinct faults in order.

    No overlap across shards. Raises if counts cannot form exact equal chunks
    when sandboxes is set, or if any fault id repeats in the input list.
    """
    chunk_size = max(1, int(chunk_size))
    if len(faults) != len(set(faults)):
        raise RuntimeError("duplicate fault ids in shard input")
    if sandboxes is not None:
        n = max(1, int(sandboxes))
        if len(faults) != n * chunk_size:
            raise RuntimeError(
                f"need exactly {n}×{chunk_size}={n * chunk_size} faults for "
                f"equal chunks; got {len(faults)}"
            )
    elif len(faults) % chunk_size != 0:
        raise RuntimeError(
            f"fault count {len(faults)} is not divisible by chunk_size={chunk_size}"
        )
    else:
        n = len(faults) // chunk_size
    shards = [list(faults[i * chunk_size : (i + 1) * chunk_size]) for i in range(n)]
    flat = [f for s in shards for f in s]
    if len(flat) != len(set(flat)):
        raise RuntimeError("shard overlap detected in contiguous chunks")
    if any(len(s) != chunk_size for s in shards):
        raise RuntimeError("uneven contiguous chunk sizes")
    return shards


def _worker_provider_smoke(
    *,
    worker_id: int,
    provider: str,
    values: dict[str, str],
    delete: bool,
) -> dict[str, Any]:
    """One sandbox: start k3s baseline and assert Ready + HTTP 200 (no fault inject)."""
    _, _, CreateSandboxFromSnapshotParams, Resources = host.import_daytona()
    report: dict[str, Any] = {
        "worker_id": worker_id,
        "provider": provider,
        "model": values.get("MODEL_NAME", ""),
        "base_url": values.get("API_BASE_URL", ""),
        "sandbox_id": None,
        "ok": False,
        "http_200": False,
        "ready": False,
    }
    daytona = host.build_daytona_client(values)
    sandbox = None
    try:
        # Placeholder fault_family arg kept for sandbox_env signature; not exported.
        env_vars = host.sandbox_env(values, fault_family="smoke", mode="2")
        params = CreateSandboxFromSnapshotParams(
            snapshot=host.SNAPSHOT_NAME,
            env_vars=env_vars,
            **host._optional_resources(CreateSandboxFromSnapshotParams, Resources),
            **host._detach_lifecycle_kwargs(CreateSandboxFromSnapshotParams),
        )
        log(
            f"[smoke w{worker_id}] provider={provider} model={report['model']} "
            f"creating detached sandbox…"
        )
        try:
            sandbox = daytona.v0.create(params, timeout=180)
        except Exception as exc:  # noqa: BLE001
            report["error"] = str(exc)
            report["credit_exhausted"] = is_infra_credit_error(exc)
            if report["credit_exhausted"]:
                log(f"[smoke w{worker_id}] CREDITS/QUOTA — cannot create sandbox: {exc}")
            else:
                log(f"[smoke w{worker_id}] create failed: {exc}")
            return report
        sid = host._sandbox_id(sandbox)
        report["sandbox_id"] = sid
        log(f"[smoke w{worker_id}] sandbox={sid}")
        # Smoke only needs scaffolding + one probe path; keep sync tiny.
        host.sync_agent_scripts(sandbox, faults=[])
        # Must apply prod-app baseline — start_k8s alone only makes the node Ready.
        try:
            uid = host.bootstrap_sandbox_baseline(sandbox, label=f"smoke-{provider}")
            report["deployment_uid"] = uid
        except Exception as exc:  # noqa: BLE001
            report["error"] = f"k8s/baseline bootstrap failed: {exc}"
            try:
                _, diag, _ = host._exec(
                    sandbox,
                    "kubectl get nodes,pods,svc,deploy -A 2>/dev/null | head -n 80; "
                    "curl -sS -o /dev/null -w 'curl=%{http_code}\\n' --max-time 5 "
                    "http://127.0.0.1:30080/ || true",
                    timeout=60,
                )
                report["diag"] = (diag or "")[-2000:]
            except Exception:  # noqa: BLE001
                pass
            log(f"[smoke w{worker_id}] FAIL bootstrap: {exc}")
            return report

        check = _check_broken(sandbox)
        report["check"] = check
        report["ready"] = bool(check.get("ready"))
        report["http_200"] = bool(check.get("http_200"))
        # Healthy baseline ⇒ NOT broken.
        report["ok"] = bool(report["ready"] and report["http_200"])
        if report["ok"]:
            log(f"[smoke w{worker_id}] PASS provider={provider} Ready+HTTP200 uid={uid}")
        else:
            report["error"] = "baseline applied but Ready+HTTP200 check still failing"
            log(f"[smoke w{worker_id}] FAIL provider={provider}: {report['error']}")
    except Exception as exc:  # noqa: BLE001
        report["error"] = str(exc)
        report["credit_exhausted"] = is_infra_credit_error(exc)
        report["trace"] = traceback.format_exc()[-1500:]
        log(f"[smoke w{worker_id}] ERROR provider={provider}: {exc}")
    finally:
        if sandbox is not None and delete:
            try:
                daytona.v0.delete(sandbox)
                report["deleted"] = True
                log(f"[smoke w{worker_id}] deleted sandbox")
            except Exception as exc:  # noqa: BLE001
                report["delete_error"] = str(exc)
        elif sandbox is not None:
            report["deleted"] = False
    return report


def run_provider_smoke(
    *,
    delete: bool = False,
    providers: tuple[str, ...] = ("openai", "mistral"),
) -> dict[str, Any]:
    """Two (or N) parallel detached sandboxes — one per provider — baseline HTTP 200 check.

    Loads OPENAI_* / MISTRAL_* from repo-root .env. No fault inject, no LLM episode.
    """
    from providers import apply_provider_to_values, read_dotenv, resolve_provider

    dotenv = read_dotenv(host.ENV_PATH)
    base_values = host.load_or_prompt_env(interactive=False)
    jobs: list[tuple[str, dict[str, str]]] = []
    for name in providers:
        cfg = resolve_provider(name, dotenv=dotenv)
        jobs.append((name, apply_provider_to_values(base_values, cfg)))

    started = time.time()
    results: list[dict[str, Any]] = []
    log(f"[smoke] launching {len(jobs)} parallel sandboxes: {', '.join(providers)}")
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        futs = {
            pool.submit(
                _worker_provider_smoke,
                worker_id=i,
                provider=name,
                values=vals,
                delete=delete,
            ): i
            for i, (name, vals) in enumerate(jobs)
        }
        for fut in as_completed(futs):
            results.append(fut.result())

    results.sort(key=lambda r: r.get("worker_id", 0))
    summary = {
        "mode": "smoke",
        "providers": list(providers),
        "sandboxes": len(results),
        "passed": sum(1 for r in results if r.get("ok")),
        "failed": sum(1 for r in results if not r.get("ok")),
        "deleted": delete,
        "elapsed_seconds": round(time.time() - started, 1),
        "workers": results,
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    out = REPORT_DIR / "smoke_openai_mistral.json"
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (ROOT / "last_smoke.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Parallel-detach state is only for live sandboxes. Smoke+delete must not leave
    # stale IDs that later show up as false errors in --status-parallel / observe.
    if delete:
        if PARALLEL_DETACH_STATE.is_file():
            try:
                raw = json.loads(PARALLEL_DETACH_STATE.read_text(encoding="utf-8"))
                if isinstance(raw, dict) and raw.get("mode") == "smoke":
                    PARALLEL_DETACH_STATE.unlink(missing_ok=True)
                    log(f"[smoke] cleared stale {PARALLEL_DETACH_STATE.name} after delete")
            except (OSError, json.JSONDecodeError):
                pass
        # Also drop these ids if they were mixed into other state files.
        gone = {str(r.get("sandbox_id")) for r in results if r.get("sandbox_id")}
        if gone:
            prune_gone_sandbox_ids(gone)
    else:
        states = []
        for r in results:
            if not r.get("sandbox_id"):
                continue
            states.append(
                {
                    "sandbox_id": r["sandbox_id"],
                    "worker_id": r.get("worker_id"),
                    "provider": r.get("provider"),
                    "model": r.get("model"),
                    "base_url": r.get("base_url"),
                    "mode": "smoke",
                    "agent_mode": "baseline",
                    "faults": [],
                    "http_200": r.get("http_200"),
                    "ready": r.get("ready"),
                    "ok": r.get("ok"),
                }
            )
        multi = {
            "catalog": "smoke",
            "mode": "smoke",
            "sandboxes": len(states),
            "states": states,
        }
        PARALLEL_DETACH_STATE.write_text(json.dumps(multi, indent=2), encoding="utf-8")
        log(f"[smoke] kept sandboxes → {PARALLEL_DETACH_STATE}")

    log(
        f"[smoke] done passed={summary['passed']}/{summary['sandboxes']} "
        f"elapsed={summary['elapsed_seconds']}s → {out}"
    )
    for r in results:
        status = "PASS" if r.get("ok") else "FAIL"
        log(
            f"  [{status}] {r.get('provider')} model={r.get('model')} "
            f"sandbox={(r.get('sandbox_id') or '')[:8]} "
            f"ready={r.get('ready')} http_200={r.get('http_200')} "
            f"{r.get('error') or ''}"
        )
    return summary



def _check_broken(sandbox) -> dict[str, Any]:
    """Return readiness/HTTP status; broken means not (ready and http_200)."""
    # Single-line python avoids shell heredoc issues through Daytona proxy.
    py = (
        "import json,subprocess,os;"
        "ns='prod-app';dep='web-api';port='30080';"
        "r=subprocess.run(['kubectl','get','deploy',dep,'-n',ns,'-o',"
        "'jsonpath={.status.readyReplicas}'],capture_output=True,text=True);"
        "ready=(r.stdout or '').strip()=='1';codes=[];"
        "urls=[f'http://127.0.0.1:{port}/',f'http://localhost:{port}/'];"
        "[codes.append((subprocess.run(['curl','-sS','-o','/dev/null','-w',"
        "'%{http_code}','--connect-timeout','2','--max-time','5',u],"
        "capture_output=True,text=True).stdout or '').strip()) for u in urls];"
        "http='200' in codes;"
        "print('HALO_CHECK='+json.dumps({'ready':ready,'http_200':http,"
        "'codes':codes,'broken':not(ready and http)}))"
    )
    code, out, err = host._exec(
        sandbox,
        f"python3 -c {json.dumps(py)}",
        timeout=60,
    )
    payload: dict[str, Any] = {"exec_code": code, "raw": (out or "")[-2000:], "err": (err or "")[-500:]}
    for line in (out or "").splitlines():
        if line.startswith("HALO_CHECK="):
            payload.update(json.loads(line[len("HALO_CHECK=") :]))
            break
    return payload


def _validate_one_fault(sandbox, fault: str) -> dict[str, Any]:
    row: dict[str, Any] = {"fault": fault, "ok": False}
    try:
        meta = host._run_fault_phases(sandbox, fault)
        row["meta"] = {k: meta.get(k) for k in ("deployment_uid", "difficulty", "summary", "set")}
        time.sleep(8)  # let probes/scheduling settle
        check = _check_broken(sandbox)
        row["check"] = check
        if not check.get("broken"):
            row["error"] = "inject succeeded but environment still Ready+HTTP200"
            return row
        row["ok"] = True
        return row
    except Exception as exc:  # noqa: BLE001
        row["error"] = str(exc)
        row["trace"] = traceback.format_exc()[-1500:]
        return row


def _worker_inject_validate(
    *,
    worker_id: int,
    values: dict[str, str],
    faults: list[str],
    delete: bool,
) -> dict[str, Any]:
    _, _, CreateSandboxFromSnapshotParams, Resources = host.import_daytona()
    report: dict[str, Any] = {
        "worker_id": worker_id,
        "faults": list(faults),
        "sandbox_id": None,
        "results": [],
        "passed": 0,
        "failed": 0,
    }
    if not faults:
        report["error"] = "empty shard"
        return report

    daytona = host.build_daytona_client(values)
    sandbox = None
    try:
        env_vars = host.sandbox_env(values, fault_family=faults[0], mode="2")
        params = CreateSandboxFromSnapshotParams(
            snapshot=host.SNAPSHOT_NAME,
            env_vars=env_vars,
            **host._optional_resources(CreateSandboxFromSnapshotParams, Resources),
            **host._detach_lifecycle_kwargs(CreateSandboxFromSnapshotParams),
        )
        log(f"[w{worker_id}] creating sandbox for {len(faults)} faults: {faults[0]}…")
        try:
            sandbox = daytona.v0.create(params, timeout=180)
        except Exception as exc:  # noqa: BLE001
            report["error"] = str(exc)
            report["credit_exhausted"] = is_infra_credit_error(exc)
            if report["credit_exhausted"]:
                log(f"[w{worker_id}] CREDITS/QUOTA — cannot create sandbox: {exc}")
            else:
                log(f"[w{worker_id}] create failed: {exc}")
            return report
        sid = host._sandbox_id(sandbox)
        report["sandbox_id"] = sid
        log(f"[w{worker_id}] sandbox={sid}")
        host.sync_agent_scripts(sandbox, faults=faults)
        try:
            host.start_k8s_in_sandbox(sandbox)
        except Exception as exc:  # noqa: BLE001
            report["error"] = f"start_k8s failed: {exc}"
            return report
        # Per-fault _run_fault_phases applies baseline before each inject (required).

        for fault in faults:
            log(f"[w{worker_id}] validate {fault}")
            row = _validate_one_fault(sandbox, fault)
            report["results"].append(row)
            if row.get("ok"):
                report["passed"] += 1
                log(f"[w{worker_id}] PASS {fault}")
            else:
                report["failed"] += 1
                log(f"[w{worker_id}] FAIL {fault}: {row.get('error')}")
    except Exception as exc:  # noqa: BLE001
        report["error"] = str(exc)
        report["trace"] = traceback.format_exc()[-2000:]
        log(f"[w{worker_id}] worker error: {exc}")
    finally:
        if sandbox is not None and delete:
            try:
                daytona.v0.delete(sandbox)
                log(f"[w{worker_id}] deleted sandbox")
            except Exception as exc:  # noqa: BLE001
                log(f"[w{worker_id}] delete warning: {exc}")
        close = getattr(daytona, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass
    return report


def run_parallel_inject_validate(
    *,
    catalog: str,
    sandboxes: int,
    faults: list[str] | None = None,
    delete: bool = True,
    max_faults: int | None = None,
) -> dict[str, Any]:
    host.apply_catalog(catalog)
    selected = list(faults) if faults is not None else list(host.FAULT_FAMILIES)
    if max_faults is not None:
        selected = selected[: max(0, max_faults)]
    shards = shard_faults(selected, sandboxes)
    # Disjointness check
    flat = [f for s in shards for f in s]
    if len(flat) != len(set(flat)):
        raise RuntimeError("shard overlap detected")
    firsts = [s[0] for s in shards]
    if len(firsts) != len(set(firsts)):
        raise RuntimeError("multiple sandboxes share the same first fault")

    values = {k: v for k, v in __import__("dotenv").dotenv_values(host.ENV_PATH).items() if v}
    # non-interactive: require keys already present
    for key in ("DAYTONA_API_KEY", "OPENROUTER_API_KEY", "WHITECIRCLE_API_KEY", "WHITECIRCLE_ENVIRONMENT_ID"):
        if not values.get(key):
            raise SystemExit(f"missing {key} in {host.ENV_PATH}")
    values.setdefault("MODEL_NAME", host.DEFAULT_MODEL)
    values.setdefault("API_BASE_URL", host.DEFAULT_BASE_URL)
    values.setdefault("WHITECIRCLE_REGION", "us")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    started = time.time()
    worker_reports: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=len(shards)) as pool:
        futs = {
            pool.submit(
                _worker_inject_validate,
                worker_id=i,
                values=values,
                faults=shard,
                delete=delete,
            ): i
            for i, shard in enumerate(shards)
        }
        for fut in as_completed(futs):
            worker_reports.append(fut.result())

    worker_reports.sort(key=lambda r: r.get("worker_id", 0))
    passed = sum(r.get("passed", 0) for r in worker_reports)
    failed = sum(r.get("failed", 0) for r in worker_reports)
    summary = {
        "mode": "inject-validate",
        "catalog": catalog,
        "sandboxes_requested": sandboxes,
        "sandboxes_used": len(shards),
        "faults_total": len(selected),
        "shard_sizes": [len(s) for s in shards],
        "shard_first_faults": firsts,
        "disjoint": True,
        "passed": passed,
        "failed": failed,
        "elapsed_seconds": round(time.time() - started, 1),
        "workers": worker_reports,
    }
    out = REPORT_DIR / f"inject_validate_{catalog}_{len(shards)}x.json"
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    md = REPORT_DIR / f"inject_validate_{catalog}_{len(shards)}x.md"
    md.write_text(_to_markdown(summary), encoding="utf-8")
    log(f"Wrote {out}")
    log(f"Wrote {md}")
    return summary


def _to_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Parallel inject validation report",
        "",
        f"- Catalog: `{summary['catalog']}`",
        f"- Sandboxes used: **{summary['sandboxes_used']}** (requested {summary['sandboxes_requested']})",
        f"- Faults: **{summary['faults_total']}**",
        f"- Passed: **{summary['passed']}** / Failed: **{summary['failed']}**",
        f"- Elapsed: {summary['elapsed_seconds']}s",
        f"- Disjoint shards: **{summary['disjoint']}**",
        f"- First fault per sandbox: {', '.join('`'+f+'`' for f in summary['shard_first_faults'])}",
        "",
        "## Per-sandbox",
        "",
    ]
    for w in summary["workers"]:
        lines.append(
            f"### Worker {w.get('worker_id')} — sandbox `{w.get('sandbox_id')}` "
            f"(pass {w.get('passed')}/{w.get('passed',0)+w.get('failed',0)})"
        )
        if w.get("error"):
            lines.append(f"- Worker error: `{w['error']}`")
        lines.append(f"- Faults: {', '.join('`'+f+'`' for f in w.get('faults') or [])}")
        for row in w.get("results") or []:
            status = "PASS" if row.get("ok") else "FAIL"
            err = row.get("error") or ""
            lines.append(f"- **{status}** `{row.get('fault')}` {err}")
        lines.append("")
    return "\n".join(lines) + "\n"


def run_parallel_suite(
    *,
    catalog: str,
    sandboxes: int,
    mode: str,
    faults: list[str] | None = None,
    values: dict[str, str] | None = None,
    provider: str = "",
    chunk_size: int | None = None,
) -> dict[str, Any]:
    """Launch N detached suites with disjoint fault shards (teacher/baseline).

    If chunk_size is set, use contiguous equal chunks (each sandbox runs that
    many distinct faults in order, no repeats across sandboxes).
    """
    host.apply_catalog(catalog)
    selected = list(faults) if faults is not None else list(host.FAULT_FAMILIES)
    if chunk_size is not None:
        shards = shard_faults_chunks(
            selected, chunk_size=int(chunk_size), sandboxes=sandboxes
        )
    else:
        shards = shard_faults(selected, sandboxes)
    flat = [f for s in shards for f in s]
    if len(flat) != len(set(flat)):
        raise RuntimeError("shard overlap detected")
    if values is None:
        values = host.load_or_prompt_env(interactive=False)
    states = []
    # Stagger creates so Mistral DeepSeek (~22 RPS) / Daytona are less likely to spike.
    stagger_s = float(os.environ.get("HALO_SANDBOX_STAGGER_SECONDS", "0.15") or "0.15")
    for i, shard in enumerate(shards):
        if i and stagger_s > 0:
            time.sleep(stagger_s)
        log(
            f"[parallel-suite] provider={provider or values.get('PROVIDER','')} "
            f"sandbox {i} faults={len(shard)} first={shard[0]} last={shard[-1]}"
        )
        try:
            host.run_detached_suite(values, mode=mode, faults=shard)
        except SystemExit as exc:
            log(f"[parallel-suite] sandbox {i} aborted: {exc}")
            break
        state = json.loads(host.DETACH_STATE.read_text(encoding="utf-8"))
        state["worker_id"] = i
        state["faults"] = shard
        state["provider"] = provider or values.get("PROVIDER", "")
        state["model"] = values.get("MODEL_NAME", "")
        state["base_url"] = values.get("API_BASE_URL", "")
        states.append(state)
    multi = {
        "catalog": catalog,
        "mode": mode,
        "provider": provider or values.get("PROVIDER", ""),
        "model": values.get("MODEL_NAME", ""),
        "sandboxes": len(states),
        "shard_first_faults": [s["faults"][0] for s in states],
        "states": states,
    }
    path = ROOT / "last_parallel_detach.json"
    path.write_text(json.dumps(multi, indent=2), encoding="utf-8")
    log(f"Wrote {path}")
    return multi


def main(argv: list[str] | None = None) -> int:
    from providers import add_provider_args, apply_provider_to_values, build_provider_jobs, read_dotenv

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--catalog", choices=("eval", "gym", "cascading"), default="gym")
    p.add_argument("--sandboxes", type=int, default=10, help="Parallel sandbox count (e.g. 10 or 100)")
    p.add_argument(
        "--mode",
        choices=("inject-validate", "suite-detach", "fetch", "status", "smoke"),
        default="inject-validate",
    )
    p.add_argument("--suite-mode", choices=("2", "3"), default="3", help="For suite-detach: 2=baseline 3=teacher")
    p.add_argument("--max-faults", type=int, default=0, help="Optional cap for faster smoke (0=all)")
    p.add_argument("--keep-sandboxes", action="store_true", help="Do not delete after inject-validate")
    p.add_argument(
        "--delete-sandboxes",
        action="store_true",
        help="With --mode fetch: delete each Daytona sandbox after download",
    )
    p.add_argument(
        "--fetch-workers",
        type=int,
        default=8,
        help="With --mode fetch: parallel download workers (default 8)",
    )
    p.add_argument(
        "--no-merge-sft",
        action="store_true",
        help="With --mode fetch: download episodes but do not append to sft/sft_traces.jsonl",
    )
    p.add_argument(
        "--state-file",
        default="",
        help="Optional path to last_parallel_detach.json (default: auto-detect)",
    )
    p.add_argument("--mid", action="store_true")
    p.add_argument("--hard", action="store_true")
    add_provider_args(p)
    args = p.parse_args(argv)

    if args.mode == "smoke":
        # Default: keep sandboxes (detached). Pass --delete-sandboxes to tear down after check.
        summary = run_provider_smoke(delete=args.delete_sandboxes)
        print(json.dumps({k: summary[k] for k in summary if k != "workers"}, indent=2))
        return 0 if summary["failed"] == 0 else 1

    if args.mode in {"fetch", "status"}:
        values = host.load_or_prompt_env(interactive=not args.yes)
        state_path = Path(args.state_file) if args.state_file.strip() else None
        if args.mode == "status":
            summary = status_all_parallel(
                values,
                workers=args.fetch_workers,
                state_path=state_path,
            )
            print(json.dumps({k: summary[k] for k in summary if k != "workers"}, indent=2))
            return 0 if summary["errors"] == 0 else 1
        summary = fetch_all_parallel(
            values,
            delete=args.delete_sandboxes,
            workers=args.fetch_workers,
            state_path=state_path,
            merge_sft=not args.no_merge_sft,
        )
        print(json.dumps({k: summary[k] for k in summary if k != "workers"}, indent=2))
        return 0 if summary["failed"] == 0 else 1

    host.apply_catalog(args.catalog)
    faults = list(host.FAULT_FAMILIES)
    if args.mid or args.hard:
        want = set()
        if args.mid:
            want.add("mid")
        if args.hard:
            want.add("hard")
        faults = [f for f in faults if host.SCENARIO_META[f]["difficulty"] in want]

    max_faults = args.max_faults or None
    if max_faults:
        faults = faults[:max_faults]

    if args.mode == "inject-validate":
        summary = run_parallel_inject_validate(
            catalog=args.catalog,
            sandboxes=args.sandboxes,
            faults=faults,
            delete=not args.keep_sandboxes,
            max_faults=None,
        )
        print(json.dumps({k: summary[k] for k in summary if k != "workers"}, indent=2))
        return 0 if summary["failed"] == 0 and not any(w.get("error") for w in summary["workers"]) else 1

    dotenv = read_dotenv(host.ENV_PATH)
    base_values = host.load_or_prompt_env(interactive=not args.yes)
    jobs = build_provider_jobs(args, dotenv=dotenv, faults=faults)
    for job in jobs:
        job_values = apply_provider_to_values(base_values, job["config"])
        run_parallel_suite(
            catalog=args.catalog,
            sandboxes=args.sandboxes,
            mode=args.suite_mode,
            faults=job["faults"],
            values=job_values,
            provider=job["provider"],
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
