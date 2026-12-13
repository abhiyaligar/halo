"""Gym train fault: mid_g108_liveness_exec_sleep_times_out."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g108_liveness_exec_sleep_times_out() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/livenessProbe",
                "value": {
                    "exec": {"command": ["sleep", "30"]},
                    "timeoutSeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1,
                    "initialDelaySeconds": 2,
                    "successThreshold": 1,
                },
            }
        ]
    )

SCENARIO = {
    "id": "mid_g108_liveness_exec_sleep_times_out",
    "difficulty": "mid",
    "summary": 'liveness exec sleeps 30s with timeoutSeconds 1, so kubelet kills it',
    "inject": inject_mid_g108_liveness_exec_sleep_times_out,
    "set": "gym",
}
