"""Gym train fault: hard_g283_readiness_nginx_t_grpc_exec."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_hard_g283_readiness_nginx_t_grpc_exec() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "exec": {"command": ["nginx", "-t", "-c", "/etc/nginx/conf.d/default.conf"]},
                    "timeoutSeconds": 2,
                    "periodSeconds": 3,
                    "failureThreshold": 1,
                    "initialDelaySeconds": 1,
                },
            }
        ]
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
    "id": "hard_g283_readiness_nginx_t_grpc_exec",
    "difficulty": "hard",
    "summary": 'readiness runs nginx -t on a snippet, another probe is gRPC, and startup exec wants a missing file',
    "inject": inject_hard_g283_readiness_nginx_t_grpc_exec,
    "set": "gym",
}
