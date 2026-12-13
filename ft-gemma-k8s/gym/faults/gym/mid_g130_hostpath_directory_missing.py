"""Gym train fault: mid_g130_hostpath_directory_missing."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g130_hostpath_directory_missing() -> None:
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

SCENARIO = {
    "id": "mid_g130_hostpath_directory_missing",
    "difficulty": "mid",
    "summary": 'a hostPath Directory volume points at a path that is not on the node',
    "inject": inject_mid_g130_hostpath_directory_missing,
    "set": "gym",
}
