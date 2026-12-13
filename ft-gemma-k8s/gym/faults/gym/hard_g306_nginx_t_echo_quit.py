"""Gym train fault: hard_g306_nginx_t_echo_quit."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g306_nginx_t_echo_quit() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "exec": {"command": ["nginx", "-t", "-c", "/etc/nginx/conf.d/default.conf"]},
                    "timeoutSeconds": 2,
                    "periodSeconds": 3,
                    "failureThreshold": 1,
                    "initialDelaySeconds": 1,
                },
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/command",
                "value": ["echo", "halo"],
            }
        ]
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "args": ["-s", "quit"],
                    "workingDir": "/etc/nginx"
                }]
            }}}
        }
    )

SCENARIO = {
    "id": "hard_g306_nginx_t_echo_quit",
    "difficulty": "hard",
    "summary": 'readiness runs nginx -t, command is echo, and args send nginx -s quit',
    "inject": inject_hard_g306_nginx_t_echo_quit,
    "set": "gym",
}
