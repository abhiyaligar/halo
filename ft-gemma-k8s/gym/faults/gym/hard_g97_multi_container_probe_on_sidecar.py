"""Gym train fault: hard_g97_multi_container_probe_on_sidecar."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment


def inject_hard_g97_multi_container_probe_on_sidecar() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "exec": {"command": ["cat", "/shared/sidecar-ready"]},
                    "initialDelaySeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1
                }
            }
        ]
    )


SCENARIO = {
    "id": "hard_g97_multi_container_probe_on_sidecar",
    "difficulty": "hard",
    "summary": "Move readiness to exec checking sidecar file that never appears",
    "inject": inject_hard_g97_multi_container_probe_on_sidecar,
    "set": "gym"
}
