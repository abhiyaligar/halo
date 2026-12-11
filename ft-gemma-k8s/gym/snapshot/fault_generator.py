#!/usr/bin/env python3
"""Compatibility shim — real implementation is gym/faults/ (utils + eval + gym).

Keeps `/opt/halo/fault_generator.py` and host imports working without rewriting
every caller. Prefer `python -m faults` or `from faults import ...` for new code.
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
# Host: .../gym/snapshot → parent has faults/. Sandbox: /opt/halo → faults/ beside shim.
_ROOT = _HERE.parent if (_HERE.parent / "faults").is_dir() else _HERE
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from faults import (  # noqa: E402
    EVAL_SCENARIOS,
    GYM_SCENARIOS,
    SCENARIOS,
    difficulty_counts,
    scenario_ids,
)
from faults.cli import main  # noqa: E402
from faults.utils.baseline import (  # noqa: E402
    any_http_200,
    baseline_manifest,
    deployment_uid,
    dump_baseline_diagnostics,
    http_targets,
    wait_for_ready,
)
from faults.utils.constants import (  # noqa: E402
    BUSYBOX,
    CONFIGMAP_APP,
    CONFIGMAP_NGINX,
    DEPLOYMENT,
    DIFFICULTY_ORDER,
    IMAGE,
    NAMESPACE,
    NODE_PORT,
    SECRET_APP,
    SERVICE,
    SERVICE_ACCOUNT,
    SERVICE_CANARY,
)
from faults.utils.k8s import (  # noqa: E402
    apply_yaml,
    json_patch_deployment,
    kubectl,
    patch_deployment,
    patch_service,
    reset_namespace,
    run,
)
from faults.utils.nginx import nginx_default_conf, replace_nginx_conf  # noqa: E402

__all__ = [
    "BUSYBOX",
    "CONFIGMAP_APP",
    "CONFIGMAP_NGINX",
    "DEPLOYMENT",
    "DIFFICULTY_ORDER",
    "EVAL_SCENARIOS",
    "GYM_SCENARIOS",
    "IMAGE",
    "NAMESPACE",
    "NODE_PORT",
    "SCENARIOS",
    "SECRET_APP",
    "SERVICE",
    "SERVICE_ACCOUNT",
    "SERVICE_CANARY",
    "any_http_200",
    "apply_yaml",
    "baseline_manifest",
    "deployment_uid",
    "difficulty_counts",
    "dump_baseline_diagnostics",
    "http_targets",
    "json_patch_deployment",
    "kubectl",
    "main",
    "nginx_default_conf",
    "patch_deployment",
    "patch_service",
    "replace_nginx_conf",
    "reset_namespace",
    "run",
    "scenario_ids",
    "wait_for_ready",
]

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001 — CLI entrypoint
        print(f"[fault_generator] ERROR: {exc}", file=sys.stderr, flush=True)
        raise SystemExit(1) from exc
