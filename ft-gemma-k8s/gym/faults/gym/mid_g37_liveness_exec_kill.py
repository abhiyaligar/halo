"""Gym train fault: mid_g37_liveness_exec_kill."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment


def inject_mid_g37_liveness_exec_kill() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/livenessProbe",
                "value": {
                    "exec": {"command": ["sh", "-c", "exit 1"]},
                    "initialDelaySeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1
                }
            }
        ]
    )


SCENARIO = {
    "id": "mid_g37_liveness_exec_kill",
    "difficulty": "mid",
    "summary": "Liveness exec `exit 1` forces continuous restarts",
    "inject": inject_mid_g37_liveness_exec_kill,
    "set": "gym"
}
