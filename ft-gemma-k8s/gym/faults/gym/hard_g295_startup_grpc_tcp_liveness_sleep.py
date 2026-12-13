"""Gym train fault: hard_g295_startup_grpc_tcp_liveness_sleep."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_hard_g295_startup_grpc_tcp_liveness_sleep() -> None:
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
                "op": "add",
                "path": "/spec/template/spec/containers/0/startupProbe",
                "value": {"tcpSocket": {"port": 9}, "failureThreshold": 2, "periodSeconds": 1, "timeoutSeconds": 1},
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

SCENARIO = {
    "id": "hard_g295_startup_grpc_tcp_liveness_sleep",
    "difficulty": "hard",
    "summary": 'startup gRPC, startup TCP, and a timing-out liveness sleep',
    "inject": inject_hard_g295_startup_grpc_tcp_liveness_sleep,
    "set": "gym",
}
