"""Gym train fault: mid_g41_ephemeral_storage_limit."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g41_ephemeral_storage_limit() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "resources": {
                "requests": {"cpu": "50m", "memory": "64Mi", "ephemeral-storage": "1Ki"},
                "limits": {"cpu": "200m", "memory": "128Mi", "ephemeral-storage": "1Ki"}
            }
        }]}}}
    })

SCENARIO = {
    "id": "mid_g41_ephemeral_storage_limit",
    "difficulty": "mid",
    "summary": 'ephemeral-storage limit 1Ki causes eviction/fail',
    "inject": inject_mid_g41_ephemeral_storage_limit,
    "set": "gym"
}
