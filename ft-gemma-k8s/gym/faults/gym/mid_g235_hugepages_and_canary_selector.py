"""Gym train fault: mid_g235_hugepages_and_canary_selector."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_service
from faults.utils.constants import SERVICE, SERVICE_CANARY

def inject_mid_g235_hugepages_and_canary_selector() -> None:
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
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "role": "canary-only"}}})
    patch_service(SERVICE_CANARY, {"spec": {"selector": {"app": "web-api", "role": "canary-only"}}})

SCENARIO = {
    "id": "mid_g235_hugepages_and_canary_selector",
    "difficulty": "mid",
    "summary": 'hugepages are requested and both Services select role=canary-only',
    "inject": inject_mid_g235_hugepages_and_canary_selector,
    "set": "gym",
}
