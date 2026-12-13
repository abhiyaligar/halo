"""Gym train fault: mid_g132_csi_driver_missing."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g132_csi_driver_missing() -> None:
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
    "id": "mid_g132_csi_driver_missing",
    "difficulty": "mid",
    "summary": 'a CSI volume names driver halo.missing.csi, so the mount never attaches',
    "inject": inject_mid_g132_csi_driver_missing,
    "set": "gym",
}
