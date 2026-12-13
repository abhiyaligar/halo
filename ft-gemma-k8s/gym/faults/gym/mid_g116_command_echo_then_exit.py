"""Gym train fault: mid_g116_command_echo_then_exit."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g116_command_echo_then_exit() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/command",
                "value": ["echo", "halo"],
            }
        ]
    )

SCENARIO = {
    "id": "mid_g116_command_echo_then_exit",
    "difficulty": "mid",
    "summary": 'web command is echo, which exits 0 and leaves no listener',
    "inject": inject_mid_g116_command_echo_then_exit,
    "set": "gym",
}
