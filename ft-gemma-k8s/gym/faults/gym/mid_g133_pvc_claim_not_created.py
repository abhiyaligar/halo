"""Gym train fault: mid_g133_pvc_claim_not_created."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g133_pvc_claim_not_created() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "data", "persistentVolumeClaim": {"claimName": "web-data-missing", "readOnly": False}},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/volumeMounts/-",
                "value": {"name": "data", "mountPath": "/data"},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/initContainers/0/volumeMounts/-",
                "value": {"name": "data", "mountPath": "/data"},
            }
        ]
    )

SCENARIO = {
    "id": "mid_g133_pvc_claim_not_created",
    "difficulty": "mid",
    "summary": 'web and init mount PVC web-data-missing, which was never created',
    "inject": inject_mid_g133_pvc_claim_not_created,
    "set": "gym",
}
