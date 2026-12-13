"""Gym train fault: mid_g202_drop_caps_and_binary_mount."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_mid_g202_drop_caps_and_binary_mount() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {"runAsUser": 101, "runAsGroup": 101, "fsGroup": 101},
                "containers": [{
                    "name": "web",
                    "securityContext": {
                        "runAsUser": 101,
                        "allowPrivilegeEscalation": False,
                        "capabilities": {"drop": ["ALL"]}
                    }
                }]
            }}}
        }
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

SCENARIO = {
    "id": "mid_g202_drop_caps_and_binary_mount",
    "difficulty": "mid",
    "summary": 'all capabilities are dropped and the nginx binary path is masked by a subPath mount',
    "inject": inject_mid_g202_drop_caps_and_binary_mount,
    "set": "gym",
}
