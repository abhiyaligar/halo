"""Gym train fault: mid_g103_web_poststart_tcp_closed."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g103_web_poststart_tcp_closed() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/lifecycle",
                "value": {"postStart": {"tcpSocket": {"port": 9}}},
            }
        ]
    )

SCENARIO = {
    "id": "mid_g103_web_poststart_tcp_closed",
    "difficulty": "mid",
    "summary": 'web postStart TCP hook dials port 9, which is closed',
    "inject": inject_mid_g103_web_poststart_tcp_closed,
    "set": "gym",
}
