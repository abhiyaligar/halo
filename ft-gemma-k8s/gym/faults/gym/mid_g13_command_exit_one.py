"""Gym train fault: mid_g13_command_exit_one."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g13_command_exit_one() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "command": ["sh", "-c", "echo boom; exit 1"]
        }]}}}
    })

SCENARIO = {
    "id": "mid_g13_command_exit_one",
    "difficulty": "mid",
    "summary": 'Container command exits 1 immediately',
    "inject": inject_mid_g13_command_exit_one,
    "set": "gym"
}
