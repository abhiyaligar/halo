"""Gym train fault: hard_g93_cpu_limit_near_zero."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_g93_cpu_limit_near_zero() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "resources": {
                "requests": {"cpu": "1m", "memory": "64Mi"},
                "limits": {"cpu": "1m", "memory": "128Mi"}
            },
            "readinessProbe": {
                "httpGet": {"path": "/healthz", "port": "http"},
                "initialDelaySeconds": 1, "periodSeconds": 2,
                "timeoutSeconds": 1, "failureThreshold": 1
            }
        }]}}}
    })

SCENARIO = {
    "id": "hard_g93_cpu_limit_near_zero",
    "difficulty": "hard",
    "summary": 'CPU limit 1m causes extreme throttling; combine with short probe timeout',
    "inject": inject_hard_g93_cpu_limit_near_zero,
    "set": "gym"
}
