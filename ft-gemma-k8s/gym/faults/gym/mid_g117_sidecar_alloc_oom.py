"""Gym train fault: mid_g117_sidecar_alloc_oom."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g117_sidecar_alloc_oom() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/1/command",
                "value": ["sh", "-c", "blob=z; while true; do blob=$blob$blob; done"],
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/1/resources",
                "value": {
                    "requests": {"cpu": "10m", "memory": "8Mi"},
                    "limits": {"cpu": "50m", "memory": "8Mi"},
                },
            }
        ]
    )

SCENARIO = {
    "id": "mid_g117_sidecar_alloc_oom",
    "difficulty": "mid",
    "summary": 'sidecar command allocates until its 8Mi limit kills the pod',
    "inject": inject_mid_g117_sidecar_alloc_oom,
    "set": "gym",
}
