"""Gym train fault: hard_g289_hostpath_dir_csi_pvc."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_hard_g289_hostpath_dir_csi_pvc() -> None:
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
    "id": "hard_g289_hostpath_dir_csi_pvc",
    "difficulty": "hard",
    "summary": 'missing hostPath directory, missing CSI driver, and missing PVC claim all block the sandbox',
    "inject": inject_hard_g289_hostpath_dir_csi_pvc,
    "set": "gym",
}
