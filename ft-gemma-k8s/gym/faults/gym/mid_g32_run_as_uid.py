"""Gym train fault: mid_g32_run_as_uid."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g32_run_as_uid() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {
            "securityContext": {"runAsUser": 1000, "runAsNonRoot": True},
            "containers": [{"name": "web", "securityContext": {"runAsUser": 1000}}]
        }}}
    })

SCENARIO = {
    "id": "mid_g32_run_as_uid",
    "difficulty": "mid",
    "summary": 'runAsUser 1000 without writable paths → nginx fail',
    "inject": inject_mid_g32_run_as_uid,
    "set": "gym"
}
