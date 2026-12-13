"""Gym train fault: mid_g206_sidecar_never_and_envfrom."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g206_sidecar_never_and_envfrom() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "sidecar",
                    "image": "busybox:sidecar-never-local",
                    "imagePullPolicy": "Never",
                    "command": ["true"]
                }]
            }}}
        }
    )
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
    "id": "mid_g206_sidecar_never_and_envfrom",
    "difficulty": "mid",
    "summary": 'sidecar image is Never-pull and its envFrom secret does not exist',
    "inject": inject_mid_g206_sidecar_never_and_envfrom,
    "set": "gym",
}
