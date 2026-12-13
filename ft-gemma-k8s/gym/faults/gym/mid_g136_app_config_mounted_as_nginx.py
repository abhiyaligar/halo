"""Gym train fault: mid_g136_app_config_mounted_as_nginx."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g136_app_config_mounted_as_nginx() -> None:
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

SCENARIO = {
    "id": "mid_g136_app_config_mounted_as_nginx",
    "difficulty": "mid",
    "summary": 'nginx-conf volume is rewired to app-config key WELCOME',
    "inject": inject_mid_g136_app_config_mounted_as_nginx,
    "set": "gym",
}
