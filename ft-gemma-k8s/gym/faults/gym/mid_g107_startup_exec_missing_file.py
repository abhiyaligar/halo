"""Gym train fault: mid_g107_startup_exec_missing_file."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g107_startup_exec_missing_file() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/startupProbe",
                "value": {
                    "exec": {"command": ["test", "-f", "/tmp/halo-booted"]},
                    "failureThreshold": 4,
                    "periodSeconds": 1,
                    "timeoutSeconds": 1,
                    "initialDelaySeconds": 0,
                },
            }
        ]
    )

SCENARIO = {
    "id": "mid_g107_startup_exec_missing_file",
    "difficulty": "mid",
    "summary": 'startup exec waits for /tmp/halo-booted, which nothing creates',
    "inject": inject_mid_g107_startup_exec_missing_file,
    "set": "gym",
}
