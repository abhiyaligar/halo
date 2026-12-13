"""Gym train fault: mid_g111_nginx_daemon_on_exits."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g111_nginx_daemon_on_exits() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/command",
                "value": ["nginx", "-g", "daemon on;"],
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/args",
                "value": ["-g", "daemon on;"],
            }
        ]
    )

SCENARIO = {
    "id": "mid_g111_nginx_daemon_on_exits",
    "difficulty": "mid",
    "summary": 'web command runs nginx with daemon on, so pid 1 exits after fork',
    "inject": inject_mid_g111_nginx_daemon_on_exits,
    "set": "gym",
}
