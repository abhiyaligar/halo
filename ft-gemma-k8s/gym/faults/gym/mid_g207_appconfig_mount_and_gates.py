"""Gym train fault: mid_g207_appconfig_mount_and_gates."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g207_appconfig_mount_and_gates() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/volumes/0",
                "value": {
                    "name": "nginx-conf",
                    "configMap": {
                        "name": "app-config",
                        "items": [{"key": "WELCOME", "path": "default.conf"}],
                    },
                },
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/readinessGates",
                "value": [{"conditionType": "halo.dev/dependencies-ready"}],
            }
        ]
    )

SCENARIO = {
    "id": "mid_g207_appconfig_mount_and_gates",
    "difficulty": "mid",
    "summary": 'app-config is mounted as nginx conf and a readiness gate is required',
    "inject": inject_mid_g207_appconfig_mount_and_gates,
    "set": "gym",
}
