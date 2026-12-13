"""Gym train fault: hard_g277_third_container_env_fieldref."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g277_third_container_env_fieldref() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/-",
                "value": {
                    "name": "metrics",
                    "image": "nginx:1.25-alpine",
                    "command": ["sh", "-c", "exit 4"],
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "16Mi"},
                        "limits": {"cpu": "50m", "memory": "32Mi"},
                    },
                },
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/env/-",
                "value": {
                    "name": "POD_TRACK",
                    "valueFrom": {"fieldRef": {"fieldPath": "metadata.labels['halo.dev/track']", "apiVersion": "v1"}},
                },
            }
        ]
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
    "id": "hard_g277_third_container_env_fieldref",
    "difficulty": "hard",
    "summary": 'extra container exits, web fieldRef label is missing, and sidecar envFrom secret is missing',
    "inject": inject_hard_g277_third_container_env_fieldref,
    "set": "gym",
}
