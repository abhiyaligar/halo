"""Gym train fault: mid_g192_quota_mem_and_secret_deleted."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SECRET_APP

def inject_mid_g192_quota_mem_and_secret_deleted() -> None:
    parts = []
    parts.append("apiVersion: v1\n")
    parts.append("kind: ResourceQuota\n")
    parts.append("metadata:\n  name: prod-quota\n")
    parts.append(f"  namespace: {NAMESPACE}\n")
    parts.append("spec:\n  hard:\n    requests.memory: 32Mi\n    limits.memory: 48Mi\n")
    apply_yaml("".join(parts))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/quota": "mem"}}}}})
    kubectl("delete", "secret", SECRET_APP, "-n", NAMESPACE, "--wait=true", "--grace-period=0")
    patch_deployment({
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/secret-gone": "app-secret", "halo.fault/wave": "1"}}}}
    })

SCENARIO = {
    "id": "mid_g192_quota_mem_and_secret_deleted",
    "difficulty": "mid",
    "summary": 'memory quota is below the pod sum and app-secret is removed',
    "inject": inject_mid_g192_quota_mem_and_secret_deleted,
    "set": "gym",
}
