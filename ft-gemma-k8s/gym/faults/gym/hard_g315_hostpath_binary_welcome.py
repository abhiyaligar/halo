"""Gym train fault: hard_g315_hostpath_binary_welcome."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_hard_g315_hostpath_binary_welcome() -> None:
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
                "path": "/spec/template/spec/containers/0/volumeMounts/0",
                "value": {
                    "name": "nginx-conf",
                    "mountPath": "/usr/sbin/nginx",
                    "subPath": "default.conf",
                    "readOnly": True,
                },
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/volumes/0",
                "value": {
                    "name": "nginx-conf",
                    "configMap": {
                        "name": "app-config",
                        "items": [{"key": "WELCOME", "path": "default.conf"}],
                    },
                },
            }
        ]
    )

SCENARIO = {
    "id": "hard_g315_hostpath_binary_welcome",
    "difficulty": "hard",
    "summary": 'missing hostPath dir, binary masked by subPath, and WELCOME mounted as nginx conf',
    "inject": inject_hard_g315_hostpath_binary_welcome,
    "set": "gym",
}
