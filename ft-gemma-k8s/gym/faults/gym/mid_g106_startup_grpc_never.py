"""Gym train fault: mid_g106_startup_grpc_never."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g106_startup_grpc_never() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/startupProbe",
                "value": {"grpc": {"port": 80, "service": "startup.Missing"}, "failureThreshold": 3, "periodSeconds": 2},
            }
        ]
    )

SCENARIO = {
    "id": "mid_g106_startup_grpc_never",
    "difficulty": "mid",
    "summary": 'startup probe is gRPC and never succeeds, so the pod stays unready',
    "inject": inject_mid_g106_startup_grpc_never,
    "set": "gym",
}
