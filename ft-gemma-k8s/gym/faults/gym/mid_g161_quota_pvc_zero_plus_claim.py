"""Gym train fault: mid_g161_quota_pvc_zero_plus_claim."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g161_quota_pvc_zero_plus_claim() -> None:
    raw = f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    persistentvolumeclaims: "0"
"""
    apply_yaml(raw)
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/spec/volumes/-", "value": {
            "name": "blocked-data",
            "persistentVolumeClaim": {"claimName": "needs-a-pvc"},
        }},
        {"op": "add", "path": "/spec/template/spec/containers/0/volumeMounts/-", "value": {
            "name": "blocked-data", "mountPath": "/var/blocked",
        }},
    ])

SCENARIO = {
    "id": "mid_g161_quota_pvc_zero_plus_claim",
    "difficulty": "mid",
    "summary": 'PVC quota is 0 and the pod mounts a new claim',
    "inject": inject_mid_g161_quota_pvc_zero_plus_claim,
    "set": "gym",
}
