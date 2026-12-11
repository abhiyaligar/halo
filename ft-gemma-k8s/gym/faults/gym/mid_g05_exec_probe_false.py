"""Gym train fault: mid_g05_exec_probe_false."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment


def inject_mid_g05_exec_probe_false() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "exec": {"command": ["false"]},
                    "initialDelaySeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1
                }
            }
        ]
    )


SCENARIO = {
    "id": "mid_g05_exec_probe_false",
    "difficulty": "mid",
    "summary": "Exec readiness probe runs `false`",
    "inject": inject_mid_g05_exec_probe_false,
    "set": "gym"
}
