"""Gym train fault: hard_g303_sidecar_bomb_never_hooks."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g303_sidecar_bomb_never_hooks() -> None:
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
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/1/lifecycle",
                "value": {
                    "postStart": {"exec": {"command": ["sh", "-c", "exit 7"]}},
                    "preStop": {"httpGet": {"path": "/", "port": 1, "scheme": "HTTP"}},
                },
            }
        ]
    )

SCENARIO = {
    "id": "hard_g303_sidecar_bomb_never_hooks",
    "difficulty": "hard",
    "summary": 'sidecar OOMs, its image is Never-pull, and its lifecycle hooks fail',
    "inject": inject_hard_g303_sidecar_bomb_never_hooks,
    "set": "gym",
}
