"""Gym train fault: mid_g105_liveness_grpc_missing_service."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g105_liveness_grpc_missing_service() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/livenessProbe",
                "value": {
                    "grpc": {"port": 80, "service": "halo.missing.Health"},
                    "initialDelaySeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1,
                    "timeoutSeconds": 1,
                    "successThreshold": 1,
                },
            }
        ]
    )

SCENARIO = {
    "id": "mid_g105_liveness_grpc_missing_service",
    "difficulty": "mid",
    "summary": 'liveness gRPC probe names a service nginx does not implement',
    "inject": inject_mid_g105_liveness_grpc_missing_service,
    "set": "gym",
}
