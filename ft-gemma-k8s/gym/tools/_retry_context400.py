#!/usr/bin/env python3
"""Delete old Daytona boxes and relaunch the 27 context-400 faults @ parallel."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import setup_and_run as host
from parallel_runner import run_parallel_suite

# Exact set that died with Modal context-overflow 400 in the prior wave.
REMAINING = [
    "easy_02_crash_loop",
    "hard_07_pvc_pending",
    "hard_08_affinity_impossible",
    "mid_01_oom",
    "mid_02_probe_path",
    "insane_02_conf_service_probe_init",
    "insane_03_netpol_and_rbac_sa",
    "insane_04_split_brain_services",
    "insane_05_cascading_quota_oom_probe",
    "mid_06_missing_configmap_ref",
    "insane_31_limitrange_quota_pdb_oom_cascade",
    "mid_07_missing_service_account",
    "insane_32_pss_readonly_nonroot_port80",
    "mid_08_bad_secret_key",
    "insane_33_init_rbac_subpath_stale_config",
    "insane_34_ambassador_sidecar_false_green",
    "mid_10_command_args",
    "insane_35_coredns_backend_svc_port_mismatch",
    "insane_36_probe_cpu_throttle_grace_storm",
    "hard_02_network_policy_deny",
    "insane_37_secret_optional_subpath_exec_probe",
    "hard_03_sidecar_crash",
    "insane_38_volume_mount_shadow_port_name",
    "hard_04_init_and_probe",
    "insane_39_init_sidecar_upstream_chain",
    "hard_05_nginx_root_500",
    "insane_40_full_stack_release_cascade",
]


def delete_all_sandboxes(values: dict[str, str]) -> int:
    daytona = host.build_daytona_client(values)
    boxes = list(daytona.v0.list())
    print(f"listed sandboxes: {len(boxes)}")
    n = 0
    for box in boxes:
        sid = str(getattr(box, "id", "") or "")
        try:
            daytona.v0.delete(box)
            n += 1
            print(f"deleted {sid[:12]}…")
            time.sleep(0.15)
        except Exception as exc:  # noqa: BLE001
            print(f"fail delete {sid[:12]}: {exc}")
    print(f"deleted_total={n}")
    return n


def main() -> int:
    values = host.load_or_prompt_env(interactive=False)
    print(
        f"MODEL={values.get('MODEL_NAME')} BASE={values.get('API_BASE_URL')}"
    )
    delete_all_sandboxes(values)

    faults = list(REMAINING)
    sandboxes = min(20, len(faults))
    print(f"retry faults={len(faults)} sandboxes={sandboxes}")
    multi = run_parallel_suite(
        catalog="eval",
        sandboxes=sandboxes,
        mode="2",
        faults=faults,
        values=values,
        provider=values.get("PROVIDER") or "openrouter",
    )
    path = ROOT / "last_parallel_detach.json"
    meta = json.loads(path.read_text(encoding="utf-8"))
    meta["catalog"] = "retry-context400"
    meta["requested_faults"] = len(faults)
    meta["prior_passed_kept"] = 13
    meta["note"] = "H200 max_model_len=131072 retry of context-overflow 400s only"
    path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "sandboxes": meta.get("sandboxes"),
                "faults": len(faults),
                "model": meta.get("model"),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
