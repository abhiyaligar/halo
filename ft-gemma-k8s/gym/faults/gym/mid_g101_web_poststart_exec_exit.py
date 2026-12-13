"""Gym train fault: mid_g101_web_poststart_exec_exit."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g101_web_poststart_exec_exit() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "lifecycle": {"postStart": {"exec": {"command": ["sh", "-c", "exit 1"]}}}
                }]
            }}}
        }
    )

SCENARIO = {
    "id": "mid_g101_web_poststart_exec_exit",
    "difficulty": "mid",
    "summary": 'web postStart exec exits 1, so the container never stays running',
    "inject": inject_mid_g101_web_poststart_exec_exit,
    "set": "gym",
}
