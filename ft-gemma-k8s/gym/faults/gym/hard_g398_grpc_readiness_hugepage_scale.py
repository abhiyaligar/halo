"""Gym train fault: hard_g398_grpc_readiness_hugepage_scale."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, kubectl
from faults.utils.constants import DEPLOYMENT, NAMESPACE

def inject_hard_g398_grpc_readiness_hugepage_scale() -> None:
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
                "op": "replace",
                "path": "/spec/template/spec/containers/0/resources",
                "value": {
                    "requests": {"cpu": "50m", "memory": "64Mi", "hugepages-2Mi": "64Mi"},
                    "limits": {"cpu": "200m", "memory": "128Mi", "hugepages-2Mi": "64Mi"},
                },
            }
        ]
    )
    kubectl("scale", "deployment", DEPLOYMENT, "-n", NAMESPACE, "--replicas=0", "--timeout=30s")

SCENARIO = {
    "id": "hard_g398_grpc_readiness_hugepage_scale",
    "difficulty": "hard",
    "summary": 'gRPC readiness, hugepages, and scale to 0',
    "inject": inject_hard_g398_grpc_readiness_hugepage_scale,
    "set": "gym",
}
