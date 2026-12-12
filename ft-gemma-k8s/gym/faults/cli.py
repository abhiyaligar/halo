"""CLI for phased fault setup (reset / apply / wait / inject)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from typing import Any

from faults import SCENARIOS, difficulty_counts, scenario_ids
from faults.utils.baseline import (
    assert_inject_broken,
    baseline_manifest,
    cluster_health_snapshot,
    deployment_uid,
    wait_for_ready,
)
from faults.utils.constants import DEPLOYMENT, NAMESPACE, NODE_PORT, SERVICE
from faults.utils.k8s import apply_yaml, reset_namespace

InjectFn = Callable[[], None]


def _meta_payload(scenario_id: str, uid: str) -> dict[str, Any]:
    meta = SCENARIOS[scenario_id]
    return {
        "namespace": NAMESPACE,
        "deployment": DEPLOYMENT,
        "service": SERVICE,
        "node_port": NODE_PORT,
        "scenario_id": scenario_id,
        "fault_family": scenario_id,
        "difficulty": meta["difficulty"],
        "summary": meta["summary"],
        "reveal_fault": False,
        "set": meta.get("set", "eval"),
        "deployment_uid": uid,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Independent K8s fault generator (utils + eval + gym catalogs)."
    )
    parser.add_argument(
        "scenario_id",
        nargs="?",
        help="scenario id (required for all-in-one mode and for --phase inject)",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="print scenario catalog as JSON and exit",
    )
    parser.add_argument(
        "--catalog",
        choices=("eval", "gym", "cascading", "all"),
        default="eval",
        help="which catalog to list / order (default: eval)",
    )
    parser.add_argument(
        "--phase",
        choices=("reset", "apply", "wait", "inject", "assert-broken", "all"),
        default="all",
        help=(
            "run one short phase (for Daytona proxy timeouts). "
            "Host should call reset -> apply -> wait(loop) -> inject "
            "(inject includes hard broken check)."
        ),
    )
    parser.add_argument(
        "--wait-seconds",
        type=int,
        default=75,
        help="max seconds for a single --phase wait attempt (default 75)",
    )
    parser.add_argument(
        "--skip-baseline-wait",
        action="store_true",
        help="all-in-one mode only: skip waiting for Ready before injecting",
    )
    args = parser.parse_args(argv)

    if args.list:
        ids = scenario_ids(catalog=args.catalog)
        catalog = [
            {
                "id": sid,
                "difficulty": SCENARIOS[sid]["difficulty"],
                "summary": SCENARIOS[sid]["summary"],
                "set": SCENARIOS[sid].get("set", "eval"),
                "reveal_fault": False,
            }
            for sid in ids
        ]
        print(
            json.dumps(
                {
                    "catalog": args.catalog,
                    "counts": difficulty_counts(catalog=args.catalog),
                    "scenarios": catalog,
                },
                indent=2,
            )
        )
        return 0

    phase = args.phase
    if phase == "reset":
        reset_namespace()
        print("HALO_PHASE=reset_ok", flush=True)
        return 0

    if phase == "apply":
        apply_yaml(baseline_manifest())
        print("HALO_PHASE=apply_ok", flush=True)
        return 0

    if phase == "wait":
        try:
            wait_for_ready(timeout_s=max(15, args.wait_seconds))
        except TimeoutError:
            print("HALO_PHASE=wait_pending", flush=True)
            return 2
        uid = deployment_uid()
        print(f"[fault_generator] baseline Deployment UID={uid}", flush=True)
        print(f"HALO_PHASE=wait_ok UID={uid}", flush=True)
        return 0

    if phase == "assert-broken":
        sid = args.scenario_id or ""
        try:
            snap = assert_inject_broken(scenario_id=sid, settle_s=0.0)
        except RuntimeError as exc:
            print(f"HALO_PHASE=assert_broken_fail {exc}", flush=True)
            print(
                f"HALO_HEALTH={json.dumps(cluster_health_snapshot())}",
                flush=True,
            )
            return 3
        print(f"HALO_HEALTH={json.dumps(snap)}", flush=True)
        print("HALO_PHASE=assert_broken_ok", flush=True)
        return 0

    if phase == "inject":
        if not args.scenario_id:
            parser.error("--phase inject requires scenario_id")
        if args.scenario_id not in SCENARIOS:
            parser.error(f"unknown scenario_id: {args.scenario_id}")
        uid = deployment_uid()
        print(f"[fault_generator] baseline Deployment UID={uid}", flush=True)
        inject: InjectFn = SCENARIOS[args.scenario_id]["inject"]
        inject()
        try:
            health = assert_inject_broken(scenario_id=args.scenario_id)
        except RuntimeError as exc:
            print(f"HALO_PHASE=inject_not_broken {exc}", flush=True)
            print(
                f"HALO_HEALTH={json.dumps(cluster_health_snapshot())}",
                flush=True,
            )
            return 3
        payload = _meta_payload(args.scenario_id, uid)
        payload["inject_health"] = health
        print(f"HALO_FAULT_META={json.dumps(payload)}", flush=True)
        print("HALO_PHASE=inject_ok", flush=True)
        return 0

    # all-in-one (local/debug only — avoid on Daytona proxy for long baselines)
    if not args.scenario_id:
        parser.error("scenario_id is required unless --list / phased mode is set")
    if args.scenario_id not in SCENARIOS:
        parser.error(f"unknown scenario_id: {args.scenario_id}")
    meta = SCENARIOS[args.scenario_id]
    inject = meta["inject"]
    reset_namespace()
    apply_yaml(baseline_manifest())
    if not args.skip_baseline_wait:
        wait_for_ready()
    uid = deployment_uid()
    print(f"[fault_generator] baseline Deployment UID={uid}", flush=True)
    inject()
    health = assert_inject_broken(scenario_id=args.scenario_id)
    payload = _meta_payload(args.scenario_id, uid)
    payload["inject_health"] = health
    print(f"HALO_FAULT_META={json.dumps(payload)}", flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001 — CLI entrypoint
        print(f"[fault_generator] ERROR: {exc}", file=sys.stderr, flush=True)
        raise SystemExit(1) from exc
