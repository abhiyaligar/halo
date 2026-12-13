"""Gym train fault: hard_g323_poststart_grpc_startup_file."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g323_poststart_grpc_startup_file() -> None:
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
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "grpc": {"port": 80},
                    "periodSeconds": 2,
                    "failureThreshold": 1,
                    "timeoutSeconds": 1,
                },
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/startupProbe",
                "value": {
                    "exec": {"command": ["test", "-f", "/tmp/halo-booted"]},
                    "failureThreshold": 4,
                    "periodSeconds": 1,
                    "timeoutSeconds": 1,
                    "initialDelaySeconds": 0,
                },
            }
        ]
    )

SCENARIO = {
    "id": "hard_g323_poststart_grpc_startup_file",
    "difficulty": "hard",
    "summary": 'postStart exits, readiness is gRPC, and startup exec wants a missing file',
    "inject": inject_hard_g323_poststart_grpc_startup_file,
    "set": "gym",
}
