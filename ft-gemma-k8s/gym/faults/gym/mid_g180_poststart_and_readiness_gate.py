"""Gym train fault: mid_g180_poststart_and_readiness_gate."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_mid_g180_poststart_and_readiness_gate() -> None:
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
                "path": "/spec/template/spec/readinessGates",
                "value": [{"conditionType": "halo.dev/dependencies-ready"}],
            }
        ]
    )

SCENARIO = {
    "id": "mid_g180_poststart_and_readiness_gate",
    "difficulty": "mid",
    "summary": 'postStart exits and a readiness gate is also never signaled',
    "inject": inject_mid_g180_poststart_and_readiness_gate,
    "set": "gym",
}
