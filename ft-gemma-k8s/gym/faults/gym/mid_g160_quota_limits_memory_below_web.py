"""Gym train fault: mid_g160_quota_limits_memory_below_web."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g160_quota_limits_memory_below_web() -> None:
    name = "prod-quota"
    apply_yaml(f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: {name}
  namespace: {NAMESPACE}
  labels:
    halo.fault/kind: memory-ceiling
spec:
  hard:
    limits.memory: 64Mi
    requests.memory: 64Mi
""")
    patch_deployment({"spec": {"template": {"metadata": {"labels": {"halo.fault/quota": "limits-mem"}}}}})

SCENARIO = {
    "id": "mid_g160_quota_limits_memory_below_web",
    "difficulty": "mid",
    "summary": 'quota limits.memory is 64Mi and the pod template is relabeled to roll',
    "inject": inject_mid_g160_quota_limits_memory_below_web,
    "set": "gym",
}
