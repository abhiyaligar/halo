"""Gym train fault: hard_g269_envfrom_cm_keys_resourcefield."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g269_envfrom_cm_keys_resourcefield() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "envFrom": [
                        {"configMapRef": {"name": "app-config"}},
                        {"secretRef": {"name": "app-secret-v2", "optional": False}}
                    ]
                }]
            }}}
        }
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/env/-",
                "value": {
                    "name": "APP_MODE",
                    "valueFrom": {"configMapKeyRef": {"name": "app-config", "key": "APP_MODE", "optional": False}},
                },
            },
            {
                "op": "add",
                "path": "/spec/template/spec/initContainers/0/env",
                "value": [{
                    "name": "BOOT_WELCOME",
                    "valueFrom": {"configMapKeyRef": {"name": "app-config", "key": "BOOT_MSG", "optional": False}},
                }],
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/env/-",
                "value": {
                    "name": "EPHEMERAL_REQ",
                    "valueFrom": {"resourceFieldRef": {"containerName": "web", "resource": "requests.ephemeral-storage", "divisor": "1"}},
                },
            }
        ]
    )

SCENARIO = {
    "id": "hard_g269_envfrom_cm_keys_resourcefield",
    "difficulty": "hard",
    "summary": 'missing secret envFrom, missing ConfigMap keys, and unset ephemeral resourceFieldRef all fail admission',
    "inject": inject_hard_g269_envfrom_cm_keys_resourcefield,
    "set": "gym",
}
