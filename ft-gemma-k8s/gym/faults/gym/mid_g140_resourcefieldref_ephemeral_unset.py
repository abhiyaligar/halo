"""Gym train fault: mid_g140_resourcefieldref_ephemeral_unset."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g140_resourcefieldref_ephemeral_unset() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/env/-",
                "value": {
                    "name": "EPHEMERAL_REQ",
                    "valueFrom": {"resourceFieldRef": {"containerName": "web", "resource": "requests.ephemeral-storage", "divisor": "1"}},
                },
            }
        ]
    )

SCENARIO = {
    "id": "mid_g140_resourcefieldref_ephemeral_unset",
    "difficulty": "mid",
    "summary": 'env resourceFieldRef asks for requests.ephemeral-storage, which web does not set',
    "inject": inject_mid_g140_resourcefieldref_ephemeral_unset,
    "set": "gym",
}
