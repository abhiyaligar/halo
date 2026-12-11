"""Gym train fault: mid_g36_command_sleep_no_server."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g36_command_sleep_no_server() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "command": ["sleep", "3600"]
        }]}}}
    })

SCENARIO = {
    "id": "mid_g36_command_sleep_no_server",
    "difficulty": "mid",
    "summary": 'Web command sleep only — no nginx process',
    "inject": inject_mid_g36_command_sleep_no_server,
    "set": "gym"
}
