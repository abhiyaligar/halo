"""Gym train fault: mid_g138_mode_000_and_uid_101."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g138_mode_000_and_uid_101() -> None:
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
    "id": "mid_g138_mode_000_and_uid_101",
    "difficulty": "mid",
    "summary": 'config and secret are mode 000 and web runs cat as uid 101 before nginx',
    "inject": inject_mid_g138_mode_000_and_uid_101,
    "set": "gym",
}
