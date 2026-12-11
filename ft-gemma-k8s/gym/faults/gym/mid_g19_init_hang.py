"""Gym train fault: mid_g19_init_hang."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g19_init_hang() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"initContainers": [{
            "name": "bootstrap",
            "command": ["sh", "-c", "sleep 360000"]
        }]}}}
    })

SCENARIO = {
    "id": "mid_g19_init_hang",
    "difficulty": "mid",
    "summary": 'Init container sleeps forever → Pod stuck Init:0/1',
    "inject": inject_mid_g19_init_hang,
    "set": "gym"
}
