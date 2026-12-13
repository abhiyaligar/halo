"""Gym train fault: mid_g143_init_and_web_cm_keys_missing."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g143_init_and_web_cm_keys_missing() -> None:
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

SCENARIO = {
    "id": "mid_g143_init_and_web_cm_keys_missing",
    "difficulty": "mid",
    "summary": 'web wants APP_MODE and init wants BOOT_MSG, neither key is in app-config',
    "inject": inject_mid_g143_init_and_web_cm_keys_missing,
    "set": "gym",
}
