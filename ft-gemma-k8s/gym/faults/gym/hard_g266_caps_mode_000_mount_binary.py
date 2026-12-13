"""Gym train fault: hard_g266_caps_mode_000_mount_binary."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g266_caps_mode_000_mount_binary() -> None:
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
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {"runAsUser": 101, "runAsGroup": 101, "fsGroup": 65534},
                "volumes": [
                    {"name": "nginx-conf", "configMap": {"name": "nginx-config", "defaultMode": 0o000}},
                    {"name": "shared", "emptyDir": {}},
                    {"name": "token", "secret": {"secretName": "app-secret", "defaultMode": 0o000}},
                ],
                "containers": [{
                    "name": "web",
                    "command": ["sh", "-c", "cat /etc/nginx/conf.d/default.conf >/dev/null && exec nginx -g 'daemon off;'"],
                    "securityContext": {"runAsUser": 101}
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
    "id": "hard_g266_caps_mode_000_mount_binary",
    "difficulty": "hard",
    "summary": 'uid 101 drops all caps, mode 000 hides config, and subPath masks the nginx binary',
    "inject": inject_hard_g266_caps_mode_000_mount_binary,
    "set": "gym",
}
