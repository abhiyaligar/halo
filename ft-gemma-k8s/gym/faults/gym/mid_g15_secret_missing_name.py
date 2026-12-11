"""Gym train fault: mid_g15_secret_missing_name."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g15_secret_missing_name() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "env": [{
                "name": "APP_TOKEN",
                "valueFrom": {"secretKeyRef": {"name": "db-credentials-v2", "key": "APP_TOKEN"}}
            }]
        }]}}}
    })

SCENARIO = {
    "id": "mid_g15_secret_missing_name",
    "difficulty": "mid",
    "summary": 'secretKeyRef name points to nonexistent secret',
    "inject": inject_mid_g15_secret_missing_name,
    "set": "gym"
}
