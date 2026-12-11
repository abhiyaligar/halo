"""Gym train fault: mid_g08_oom_sidecar_limit."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g08_oom_sidecar_limit() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "sidecar",
            "command": ["sh", "-c", "dd if=/dev/zero of=/dev/shm/x bs=1M count=20 || sleep 3600"],
            "resources": {
                "requests": {"cpu": "10m", "memory": "4Mi"},
                "limits": {"cpu": "50m", "memory": "4Mi"}
            }
        }]}}}
    })

SCENARIO = {
    "id": "mid_g08_oom_sidecar_limit",
    "difficulty": "mid",
    "summary": 'Sidecar memory 4Mi → OOM; whole pod not Ready',
    "inject": inject_mid_g08_oom_sidecar_limit,
    "set": "gym"
}
