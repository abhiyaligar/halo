"""Gym train fault: hard_g334_kill_share_deadline_hooks."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g334_kill_share_deadline_hooks() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {
            "shareProcessNamespace": True,
            "containers": [{
                "name": "sidecar",
                "command": ["sh", "-c", "sleep 2; kill -TERM 1; sleep 3600"],
                "resources": {
                    "requests": {"cpu": "10m", "memory": "16Mi"},
                    "limits": {"cpu": "50m", "memory": "32Mi"},
                },
            }],
        }}}
    })
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/1/lifecycle",
                "value": {
                    "postStart": {"exec": {"command": ["sh", "-c", "exit 7"]}},
                },
            }
        ]
    )

SCENARIO = {
    "id": "hard_g334_kill_share_deadline_hooks",
    "difficulty": "hard",
    "summary": "shareProcessNamespace sidecar kills PID 1 and postStart exits 7",
    "inject": inject_hard_g334_kill_share_deadline_hooks,
    "set": "gym",
}
