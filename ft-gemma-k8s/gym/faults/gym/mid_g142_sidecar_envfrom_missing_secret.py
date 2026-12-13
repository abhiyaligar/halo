"""Gym train fault: mid_g142_sidecar_envfrom_missing_secret."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g142_sidecar_envfrom_missing_secret() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "sidecar",
                    "envFrom": [{"secretRef": {"name": "sidecar-secrets", "optional": False}}],
                    "env": [{"name": "SIDECAR_MODE", "value": "required"}]
                }]
            }}}
        }
    )

SCENARIO = {
    "id": "mid_g142_sidecar_envfrom_missing_secret",
    "difficulty": "mid",
    "summary": 'sidecar envFrom requires secret sidecar-secrets',
    "inject": inject_mid_g142_sidecar_envfrom_missing_secret,
    "set": "gym",
}
