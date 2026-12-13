"""Gym train fault: mid_g112_nginx_args_signal_quit."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g112_nginx_args_signal_quit() -> None:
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
    "id": "mid_g112_nginx_args_signal_quit",
    "difficulty": "mid",
    "summary": 'web args become nginx -s quit from /etc/nginx, so the process exits',
    "inject": inject_mid_g112_nginx_args_signal_quit,
    "set": "gym",
}
