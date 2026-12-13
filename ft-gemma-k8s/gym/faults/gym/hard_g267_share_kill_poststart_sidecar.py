"""Gym train fault: hard_g267_share_kill_poststart_sidecar."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g267_share_kill_poststart_sidecar() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "shareProcessNamespace": True,
                "containers": [{
                    "name": "sidecar",
                    "command": ["sh", "-c", "sleep 4; kill -TERM 1; sleep 3600"],
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "16Mi"},
                        "limits": {"cpu": "50m", "memory": "32Mi"}
                    }
                }]
            }}}
        }
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "lifecycle": {"postStart": {"exec": {"command": ["sh", "-c", "exit 1"]}}}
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
    "id": "hard_g267_share_kill_poststart_sidecar",
    "difficulty": "hard",
    "summary": 'sidecar kills pid 1, web postStart exits, and sidecar lifecycle hooks fail',
    "inject": inject_hard_g267_share_kill_poststart_sidecar,
    "set": "gym",
}
