"""Gym train fault: mid_g16_cm_keyref_missing."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g16_cm_keyref_missing() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "env": [{
                "name": "APP_MODE",
                "valueFrom": {
                    "configMapKeyRef": {"name": "app-config", "key": "APP_MODE_MISSING"}
                }
            }]
        }]}}}
    })

SCENARIO = {
    "id": "mid_g16_cm_keyref_missing",
    "difficulty": "mid",
    "summary": 'configMapKeyRef key APP_MODE missing from app-config',
    "inject": inject_mid_g16_cm_keyref_missing,
    "set": "gym"
}
