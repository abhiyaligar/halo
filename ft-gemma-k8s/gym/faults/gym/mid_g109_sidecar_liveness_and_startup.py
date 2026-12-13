"""Gym train fault: mid_g109_sidecar_liveness_and_startup."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g109_sidecar_liveness_and_startup() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/1/livenessProbe",
                "value": {"exec": {"command": ["false"]}, "periodSeconds": 2, "failureThreshold": 1, "timeoutSeconds": 1},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/1/startupProbe",
                "value": {"tcpSocket": {"port": 1}, "failureThreshold": 1, "periodSeconds": 1},
            }
        ]
    )

SCENARIO = {
    "id": "mid_g109_sidecar_liveness_and_startup",
    "difficulty": "mid",
    "summary": 'sidecar gains a failing exec liveness probe and a TCP startup probe',
    "inject": inject_mid_g109_sidecar_liveness_and_startup,
    "set": "gym",
}
