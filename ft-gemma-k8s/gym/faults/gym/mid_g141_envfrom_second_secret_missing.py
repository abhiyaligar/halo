"""Gym train fault: mid_g141_envfrom_second_secret_missing."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g141_envfrom_second_secret_missing() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "envFrom": [
                        {"configMapRef": {"name": "app-config"}},
                        {"secretRef": {"name": "app-secret-v2", "optional": False}}
                    ]
                }]
            }}}
        }
    )

SCENARIO = {
    "id": "mid_g141_envfrom_second_secret_missing",
    "difficulty": "mid",
    "summary": 'envFrom keeps app-config and adds a required secret app-secret-v2',
    "inject": inject_mid_g141_envfrom_second_secret_missing,
    "set": "gym",
}
