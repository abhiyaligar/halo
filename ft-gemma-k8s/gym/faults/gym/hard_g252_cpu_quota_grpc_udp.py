"""Gym train fault: hard_g252_cpu_quota_grpc_udp."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment, patch_service
from faults.utils.constants import NAMESPACE, NODE_PORT, SERVICE

def inject_hard_g252_cpu_quota_grpc_udp() -> None:
    apply_yaml(
        "apiVersion: v1\nkind: ResourceQuota\nmetadata:\n  name: prod-quota\n  namespace: "
        + NAMESPACE
        + "\nspec:\n  hard:\n    requests.cpu: 20m\n    limits.cpu: 50m\n"
    )
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "resources": {
                "requests": {"cpu": "40m", "memory": "64Mi"},
                "limits": {"cpu": "40m", "memory": "128Mi"},
            },
        }]}}}
    })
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
    "id": "hard_g252_cpu_quota_grpc_udp",
    "difficulty": "hard",
    "summary": 'CPU quota rejects the pod, readiness is gRPC, and the Service is UDP',
    "inject": inject_hard_g252_cpu_quota_grpc_udp,
    "set": "gym",
}
