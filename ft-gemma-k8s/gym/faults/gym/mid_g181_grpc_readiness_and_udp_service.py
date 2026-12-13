"""Gym train fault: mid_g181_grpc_readiness_and_udp_service."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_service
from faults.utils.constants import NODE_PORT, SERVICE

def inject_mid_g181_grpc_readiness_and_udp_service() -> None:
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
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "http", "nodePort": NODE_PORT, "protocol": "UDP"
    }]}})

SCENARIO = {
    "id": "mid_g181_grpc_readiness_and_udp_service",
    "difficulty": "mid",
    "summary": 'readiness is gRPC and the Service port is UDP',
    "inject": inject_mid_g181_grpc_readiness_and_udp_service,
    "set": "gym",
}
