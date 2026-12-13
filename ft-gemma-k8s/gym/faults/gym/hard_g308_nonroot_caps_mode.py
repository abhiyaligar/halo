"""Gym train fault: hard_g308_nonroot_caps_mode."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_hard_g308_nonroot_caps_mode() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {"runAsNonRoot": True},
                "containers": [{"name": "web", "securityContext": {"runAsNonRoot": True, "allowPrivilegeEscalation": False}}]
            }}}
        }
    )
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

SCENARIO = {
    "id": "hard_g308_nonroot_caps_mode",
    "difficulty": "hard",
    "summary": 'runAsNonRoot, dropped capabilities, and mode 000 files',
    "inject": inject_hard_g308_nonroot_caps_mode,
    "set": "gym",
}
