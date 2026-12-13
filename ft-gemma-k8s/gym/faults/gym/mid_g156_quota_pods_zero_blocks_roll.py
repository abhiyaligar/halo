"""Gym train fault: mid_g156_quota_pods_zero_blocks_roll."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g156_quota_pods_zero_blocks_roll() -> None:
    manifest = "\n".join([
        "apiVersion: v1",
        "kind: ResourceQuota",
        "metadata:",
        "  name: prod-quota",
        f"  namespace: {NAMESPACE}",
        "spec:",
        "  hard:",
        '    pods: "0"',
    ])
    apply_yaml(manifest)
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/quota": "pods-0"}}}}})

SCENARIO = {
    "id": "mid_g156_quota_pods_zero_blocks_roll",
    "difficulty": "mid",
    "summary": 'ResourceQuota pods=0 rejects the recreated pod',
    "inject": inject_mid_g156_quota_pods_zero_blocks_roll,
    "set": "gym",
}
