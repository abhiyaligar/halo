"""Gym train fault: mid_g122_nonroot_drops_all_caps."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g122_nonroot_drops_all_caps() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {"runAsUser": 101, "runAsGroup": 101, "fsGroup": 101},
                "containers": [{
                    "name": "web",
                    "securityContext": {
                        "runAsUser": 101,
                        "allowPrivilegeEscalation": False,
                        "capabilities": {"drop": ["ALL"]}
                    }
                }]
            }}}
        }
    )

SCENARIO = {
    "id": "mid_g122_nonroot_drops_all_caps",
    "difficulty": "mid",
    "summary": 'web runs as uid 101 with all capabilities dropped, so it cannot bind port 80',
    "inject": inject_mid_g122_nonroot_drops_all_caps,
    "set": "gym",
}
