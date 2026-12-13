"""Gym train fault: hard_g390_limits_mem_welcome_metrics."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment, patch_service
from faults.utils.constants import NAMESPACE, NODE_PORT, SERVICE

def inject_hard_g390_limits_mem_welcome_metrics() -> None:
    name = "prod-quota"
    apply_yaml(f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: {name}
  namespace: {NAMESPACE}
  labels:
    halo.fault/kind: memory-ceiling
spec:
  hard:
    limits.memory: 64Mi
    requests.memory: 64Mi
""")
    patch_deployment({"spec": {"template": {"metadata": {"labels": {"halo.fault/quota": "limits-mem"}}}}})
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
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/spec/containers/0/ports/-", "value": {"name": "metrics", "containerPort": 9090}},
    ])
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "metrics", "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "hard_g390_limits_mem_welcome_metrics",
    "difficulty": "hard",
    "summary": 'memory limit quota, WELCOME as conf, and metrics targetPort',
    "inject": inject_hard_g390_limits_mem_welcome_metrics,
    "set": "gym",
}
