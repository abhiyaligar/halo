"""Gym train fault: hard_g366_scheduler_pvc_quota_init."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g366_scheduler_pvc_quota_init() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "schedulerName": "halo-missing-scheduler",
                "nodeSelector": {"kubernetes.io/os": "windows", "kubernetes.io/arch": "s390x"},
                "containers": [{"name": "web"}]
            }}}
        }
    )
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
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/initContainers/0/command",
                "value": ["sh", "-c", "echo init-failed; exit 3"],
            }
        ]
    )

SCENARIO = {
    "id": "hard_g366_scheduler_pvc_quota_init",
    "difficulty": "hard",
    "summary": 'missing scheduler, PVC quota 0, and init exit 3',
    "inject": inject_hard_g366_scheduler_pvc_quota_init,
    "set": "gym",
}
