"""Gym train fault: mid_g17_envfrom_missing_cm."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g17_envfrom_missing_cm() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "envFrom": [{"configMapRef": {"name": "app-config-v2"}}]
        }]}}}
    })

SCENARIO = {
    "id": "mid_g17_envfrom_missing_cm",
    "difficulty": "mid",
    "summary": 'envFrom configMapRef to deleted-style missing ConfigMap',
    "inject": inject_mid_g17_envfrom_missing_cm,
    "set": "gym"
}
