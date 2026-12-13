"""Gym train fault: hard_g268_grpc_startup_liveness_tcp."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_hard_g268_grpc_startup_liveness_tcp() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/startupProbe",
                "value": {"grpc": {"port": 80, "service": "startup.Missing"}, "failureThreshold": 3, "periodSeconds": 2},
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/livenessProbe",
                "value": {
                    "exec": {"command": ["sleep", "30"]},
                    "timeoutSeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1,
                    "initialDelaySeconds": 2,
                    "successThreshold": 1,
                },
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/startupProbe",
                "value": {"tcpSocket": {"port": 9}, "failureThreshold": 2, "periodSeconds": 1, "timeoutSeconds": 1},
            }
        ]
    )

SCENARIO = {
    "id": "hard_g268_grpc_startup_liveness_tcp",
    "difficulty": "hard",
    "summary": 'startup is gRPC, liveness exec sleeps past its timeout, and startup TCP dials port 9',
    "inject": inject_hard_g268_grpc_startup_liveness_tcp,
    "set": "gym",
}
