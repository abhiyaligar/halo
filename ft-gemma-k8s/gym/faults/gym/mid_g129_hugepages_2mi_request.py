"""Gym train fault: mid_g129_hugepages_2mi_request."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g129_hugepages_2mi_request() -> None:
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
    "id": "mid_g129_hugepages_2mi_request",
    "difficulty": "mid",
    "summary": 'web requests hugepages-2Mi that the node does not provide',
    "inject": inject_mid_g129_hugepages_2mi_request,
    "set": "gym",
}
