"""Gym train fault: mid_g45_secret_volume_missing."""
from __future__ import annotations
from faults.utils.k8s import json_patch_deployment

def inject_mid_g45_secret_volume_missing() -> None:
    json_patch_deployment([
        {"op": "replace", "path": "/spec/template/spec/volumes", "value": [
            {"name": "nginx-conf", "configMap": {"name": "nginx-config"}},
            {"name": "shared", "emptyDir": {}},
            {"name": "token", "secret": {"secretName": "missing-app-secret"}},
        ]},
    ])

SCENARIO = {
    "id": "mid_g45_secret_volume_missing",
    "difficulty": "mid",
    "summary": 'Projected secret volume name wrong → mount error',
    "inject": inject_mid_g45_secret_volume_missing,
    "set": "gym"
}
