"""Gym train fault: mid_g199_node_name_and_hugepages."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g199_node_name_and_hugepages() -> None:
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
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/resources",
                "value": {
                    "requests": {"cpu": "50m", "memory": "64Mi", "hugepages-2Mi": "64Mi"},
                    "limits": {"cpu": "200m", "memory": "128Mi", "hugepages-2Mi": "64Mi"},
                },
            }
        ]
    )

SCENARIO = {
    "id": "mid_g199_node_name_and_hugepages",
    "difficulty": "mid",
    "summary": 'nodeName is fake and web also requests hugepages',
    "inject": inject_mid_g199_node_name_and_hugepages,
    "set": "gym",
}
