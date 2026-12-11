"""Gym train fault: mid_g09_cpu_request_unschedulable."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g09_cpu_request_unschedulable() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "resources": {
                "requests": {"cpu": "32", "memory": "64Mi"},
                "limits": {"cpu": "32", "memory": "128Mi"}
            }
        }]}}}
    })

SCENARIO = {
    "id": "mid_g09_cpu_request_unschedulable",
    "difficulty": "mid",
    "summary": 'CPU request 32 cores → Pending Insufficient cpu',
    "inject": inject_mid_g09_cpu_request_unschedulable,
    "set": "gym"
}
