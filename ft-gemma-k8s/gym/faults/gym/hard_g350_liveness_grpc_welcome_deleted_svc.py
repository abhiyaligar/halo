"""Gym train fault: hard_g350_liveness_grpc_welcome_deleted_svc."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, kubectl
from faults.utils.constants import NAMESPACE, SERVICE

def inject_hard_g350_liveness_grpc_welcome_deleted_svc() -> None:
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
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/volumes/0",
                "value": {
                    "name": "nginx-conf",
                    "configMap": {
                        "name": "app-config",
                        "items": [{"key": "WELCOME", "path": "default.conf"}],
                    },
                },
            }
        ]
    )
    kubectl("delete", "svc", SERVICE, "-n", NAMESPACE, "--wait=true", "--ignore-not-found=true")

SCENARIO = {
    "id": "hard_g350_liveness_grpc_welcome_deleted_svc",
    "difficulty": "hard",
    "summary": 'gRPC liveness, WELCOME as conf, and Service deleted',
    "inject": inject_hard_g350_liveness_grpc_welcome_deleted_svc,
    "set": "gym",
}
