"""Gym train fault: mid_g10_memory_request_unschedulable."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g10_memory_request_unschedulable() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "resources": {
                "requests": {"cpu": "50m", "memory": "512Gi"},
                "limits": {"cpu": "200m", "memory": "512Gi"}
            }
        }]}}}
    })

SCENARIO = {
    "id": "mid_g10_memory_request_unschedulable",
    "difficulty": "mid",
    "summary": 'Memory request 512Gi → Pending Insufficient memory',
    "inject": inject_mid_g10_memory_request_unschedulable,
    "set": "gym"
}
