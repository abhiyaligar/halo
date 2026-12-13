"""Gym train fault: mid_g185_nonroot_and_projected_secret."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_mid_g185_nonroot_and_projected_secret() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {"runAsNonRoot": True},
                "containers": [{"name": "web", "securityContext": {"runAsNonRoot": True, "allowPrivilegeEscalation": False}}]
            }}}
        }
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/volumes/2",
                "value": {
                    "name": "token",
                    "projected": {"sources": [
                        {"secret": {"name": "app-secret", "items": [{"key": "NO_SUCH_TOKEN", "path": "token"}]}},
                        {"configMap": {"name": "app-config", "items": [{"key": "WELCOME", "path": "welcome"}]}},
                    ]},
                },
            }
        ]
    )

SCENARIO = {
    "id": "mid_g185_nonroot_and_projected_secret",
    "difficulty": "mid",
    "summary": 'runAsNonRoot is set and the token volume projects a missing key',
    "inject": inject_mid_g185_nonroot_and_projected_secret,
    "set": "gym",
}
