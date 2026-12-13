"""Gym train fault: hard_g276_init_bomb_exit_never."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g276_init_bomb_exit_never() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "initContainers": [{
                    "name": "bootstrap",
                    "command": ["sh", "-c", "blob=x; while true; do blob=$blob$blob; done"],
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "8Mi"},
                        "limits": {"cpu": "50m", "memory": "8Mi"}
                    }
                }]
            }}}
        }
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/initContainers/0/command",
                "value": ["sh", "-c", "echo init-failed; exit 3"],
            }
        ]
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "initContainers": [{
                    "name": "bootstrap",
                    "image": "nginx:init-never-local",
                    "imagePullPolicy": "Never",
                    "command": ["true"]
                }]
            }}}
        }
    )

SCENARIO = {
    "id": "hard_g276_init_bomb_exit_never",
    "difficulty": "hard",
    "summary": 'init memory-bombs, is also set to exit, and its image is Never-pull',
    "inject": inject_hard_g276_init_bomb_exit_never,
    "set": "gym",
}
