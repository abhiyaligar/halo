"""Gym train fault: mid_g222_init_exit_and_limits_cpu_quota."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g222_init_exit_and_limits_cpu_quota() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/initContainers/0/command",
                "value": ["sh", "-c", "echo init-failed; exit 3"],
            }
        ]
    )
    apply_yaml(f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    limits.cpu: "100m"
    requests.cpu: "100m"
""")
    json_patch_deployment([
        {"op": "replace", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/quota": "limits-cpu"}},
    ])

SCENARIO = {
    "id": "mid_g222_init_exit_and_limits_cpu_quota",
    "difficulty": "mid",
    "summary": 'init exits 3 and quota limits.cpu is below the web limit',
    "inject": inject_mid_g222_init_exit_and_limits_cpu_quota,
    "set": "gym",
}
