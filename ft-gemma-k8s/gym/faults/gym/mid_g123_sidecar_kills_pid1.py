"""Gym train fault: mid_g123_sidecar_kills_pid1."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g123_sidecar_kills_pid1() -> None:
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

SCENARIO = {
    "id": "mid_g123_sidecar_kills_pid1",
    "difficulty": "mid",
    "summary": 'shareProcessNamespace lets the sidecar send TERM to pid 1',
    "inject": inject_mid_g123_sidecar_kills_pid1,
    "set": "gym",
}
