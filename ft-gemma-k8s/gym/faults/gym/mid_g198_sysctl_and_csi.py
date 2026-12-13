"""Gym train fault: mid_g198_sysctl_and_csi."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g198_sysctl_and_csi() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/securityContext",
                "value": {"sysctls": [{"name": "kernel.msgmax", "value": "65536"}]},
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "csi-missing", "csi": {"driver": "halo.missing.csi", "volumeAttributes": {"id": "none"}}},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/volumeMounts/-",
                "value": {"name": "csi-missing", "mountPath": "/mnt/csi", "readOnly": True},
            }
        ]
    )

SCENARIO = {
    "id": "mid_g198_sysctl_and_csi",
    "difficulty": "mid",
    "summary": 'an unsafe sysctl is set and a missing CSI driver is mounted',
    "inject": inject_mid_g198_sysctl_and_csi,
    "set": "gym",
}
