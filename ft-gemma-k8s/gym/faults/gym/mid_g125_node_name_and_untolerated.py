"""Gym train fault: mid_g125_node_name_and_untolerated."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g125_node_name_and_untolerated() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/nodeName",
                "value": "halo-no-such-worker",
            },
            {
                "op": "add",
                "path": "/spec/template/spec/tolerations",
                "value": [{"key": "halo", "operator": "Equal", "value": "block", "effect": "NoSchedule"}],
            }
        ]
    )

SCENARIO = {
    "id": "mid_g125_node_name_and_untolerated",
    "difficulty": "mid",
    "summary": 'nodeName targets a missing worker and a NoSchedule toleration is unused',
    "inject": inject_mid_g125_node_name_and_untolerated,
    "set": "gym",
}
