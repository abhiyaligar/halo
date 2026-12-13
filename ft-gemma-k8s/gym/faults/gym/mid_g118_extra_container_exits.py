"""Gym train fault: mid_g118_extra_container_exits."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g118_extra_container_exits() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/-",
                "value": {
                    "name": "metrics",
                    "image": "nginx:1.25-alpine",
                    "command": ["sh", "-c", "exit 4"],
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "16Mi"},
                        "limits": {"cpu": "50m", "memory": "32Mi"},
                    },
                },
            }
        ]
    )

SCENARIO = {
    "id": "mid_g118_extra_container_exits",
    "difficulty": "mid",
    "summary": 'a third container named metrics is added and exits 4',
    "inject": inject_mid_g118_extra_container_exits,
    "set": "gym",
}
