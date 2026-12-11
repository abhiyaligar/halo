"""Gym train fault: hard_g96_secret_cm_volume_permissions."""
from __future__ import annotations
from faults.utils.k8s import json_patch_deployment

def inject_hard_g96_secret_cm_volume_permissions() -> None:
    json_patch_deployment([
        {"op": "replace", "path": "/spec/template/spec/volumes", "value": [
            {"name": "nginx-conf", "emptyDir": {}},
            {"name": "shared", "emptyDir": {}},
            {"name": "token", "secret": {"secretName": "app-secret"}},
        ]},
    ])

SCENARIO = {
    "id": "hard_g96_secret_cm_volume_permissions",
    "difficulty": "hard",
    "summary": 'Replace nginx conf mount with emptyDir so default.conf missing',
    "inject": inject_hard_g96_secret_cm_volume_permissions,
    "set": "gym"
}
