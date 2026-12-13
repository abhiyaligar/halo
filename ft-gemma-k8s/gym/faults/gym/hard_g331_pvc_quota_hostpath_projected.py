"""Gym train fault: hard_g331_pvc_quota_hostpath_projected."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g331_pvc_quota_hostpath_projected() -> None:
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
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "missing-dir", "hostPath": {"path": "/var/lib/halo-missing-dir", "type": "Directory"}},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/volumeMounts/-",
                "value": {"name": "missing-dir", "mountPath": "/mnt/halo-missing"},
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/volumes/2",
                "value": {
                    "name": "token",
                    "projected": {"sources": [
                        {"secret": {"name": "app-secret", "items": [{"key": "NO_SUCH_TOKEN", "path": "token"}]}},
                        {"configMap": {"name": "app-config", "items": [{"key": "WELCOME", "path": "welcome"}]}},
                    ]},
                },
            }
        ]
    )

SCENARIO = {
    "id": "hard_g331_pvc_quota_hostpath_projected",
    "difficulty": "hard",
    "summary": 'PVC quota is 0, a hostPath dir is missing, and the projected token key is missing',
    "inject": inject_hard_g331_pvc_quota_hostpath_projected,
    "set": "gym",
}
