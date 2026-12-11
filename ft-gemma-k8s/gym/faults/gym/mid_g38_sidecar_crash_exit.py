"""Gym train fault: mid_g38_sidecar_crash_exit."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g38_sidecar_crash_exit() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "sidecar",
            "command": ["sh", "-c", "exit 2"]
        }]}}}
    })

SCENARIO = {
    "id": "mid_g38_sidecar_crash_exit",
    "difficulty": "mid",
    "summary": 'Sidecar command exits → pod not Ready (multi-container)',
    "inject": inject_mid_g38_sidecar_crash_exit,
    "set": "gym"
}
