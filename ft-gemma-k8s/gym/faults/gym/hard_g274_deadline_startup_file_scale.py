"""Gym train fault: hard_g274_deadline_startup_file_scale."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g274_deadline_startup_file_scale() -> None:
    patch_deployment({"spec": {"replicas": 0}}, recreate=False)
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/startupProbe",
                "value": {
                    "exec": {"command": ["test", "-f", "/tmp/never-boot"]},
                    "failureThreshold": 2,
                    "periodSeconds": 1,
                },
            },
            {"op": "replace", "path": "/spec/replicas", "value": 1},
        ]
    )

SCENARIO = {
    "id": "hard_g274_deadline_startup_file_scale",
    "difficulty": "hard",
    "summary": "replicas=0 plus startupProbe exec for missing file on return attempt",
    "inject": inject_hard_g274_deadline_startup_file_scale,
    "set": "gym",
}
