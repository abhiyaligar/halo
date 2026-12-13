"""Gym train fault: mid_g159_quota_limits_cpu_below_web."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g159_quota_limits_cpu_below_web() -> None:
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
    "id": "mid_g159_quota_limits_cpu_below_web",
    "difficulty": "mid",
    "summary": 'quota limits.cpu is 100m, below the web container limit',
    "inject": inject_mid_g159_quota_limits_cpu_below_web,
    "set": "gym",
}
