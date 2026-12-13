"""Gym train fault: mid_g158_quota_memory_below_pod_sum."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g158_quota_memory_below_pod_sum() -> None:
    parts = []
    parts.append("apiVersion: v1\n")
    parts.append("kind: ResourceQuota\n")
    parts.append("metadata:\n  name: prod-quota\n")
    parts.append(f"  namespace: {NAMESPACE}\n")
    parts.append("spec:\n  hard:\n    requests.memory: 32Mi\n    limits.memory: 48Mi\n")
    apply_yaml("".join(parts))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/quota": "mem"}}}}})

SCENARIO = {
    "id": "mid_g158_quota_memory_below_pod_sum",
    "difficulty": "mid",
    "summary": 'quota requests.memory is 32Mi, below init+web+sidecar',
    "inject": inject_mid_g158_quota_memory_below_pod_sum,
    "set": "gym",
}
