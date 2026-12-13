"""Gym train fault: hard_g380_startup_tcp_resourcefield_canary."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_service
from faults.utils.constants import SERVICE, SERVICE_CANARY

def inject_hard_g380_startup_tcp_resourcefield_canary() -> None:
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
                "op": "add",
                "path": "/spec/template/spec/containers/0/env/-",
                "value": {
                    "name": "EPHEMERAL_REQ",
                    "valueFrom": {"resourceFieldRef": {"containerName": "web", "resource": "requests.ephemeral-storage", "divisor": "1"}},
                },
            }
        ]
    )
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "role": "canary-only"}}})
    patch_service(SERVICE_CANARY, {"spec": {"selector": {"app": "web-api", "role": "canary-only"}}})

SCENARIO = {
    "id": "hard_g380_startup_tcp_resourcefield_canary",
    "difficulty": "hard",
    "summary": 'startup TCP, unset resourceFieldRef, and canary-only selectors',
    "inject": inject_hard_g380_startup_tcp_resourcefield_canary,
    "set": "gym",
}
