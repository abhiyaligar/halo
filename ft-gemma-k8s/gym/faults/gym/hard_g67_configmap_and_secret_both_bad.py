"""Gym train fault: hard_g67_configmap_and_secret_both_bad."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_g67_configmap_and_secret_both_bad() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "envFrom": [{"configMapRef": {"name": "app-config-missing"}}],
            "env": [{
                "name": "APP_TOKEN",
                "valueFrom": {"secretKeyRef": {"name": "app-secret", "key": "WRONG"}}
            }]
        }]}}}
    })

SCENARIO = {
    "id": "hard_g67_configmap_and_secret_both_bad",
    "difficulty": "hard",
    "summary": 'envFrom missing CM and secretKeyRef missing key',
    "inject": inject_hard_g67_configmap_and_secret_both_bad,
    "set": "gym"
}
