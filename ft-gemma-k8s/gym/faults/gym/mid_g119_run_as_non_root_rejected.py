"""Gym train fault: mid_g119_run_as_non_root_rejected."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g119_run_as_non_root_rejected() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {"runAsNonRoot": True},
                "containers": [{"name": "web", "securityContext": {"runAsNonRoot": True, "allowPrivilegeEscalation": False}}]
            }}}
        }
    )

SCENARIO = {
    "id": "mid_g119_run_as_non_root_rejected",
    "difficulty": "mid",
    "summary": 'runAsNonRoot is set while the nginx image still runs as root',
    "inject": inject_mid_g119_run_as_non_root_rejected,
    "set": "gym",
}
