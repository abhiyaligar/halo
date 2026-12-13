"""Gym train fault: mid_g115_image_digest_not_in_registry."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g115_image_digest_not_in_registry() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/image",
                "value": "nginx@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/imagePullPolicy",
                "value": "Always",
            }
        ]
    )

SCENARIO = {
    "id": "mid_g115_image_digest_not_in_registry",
    "difficulty": "mid",
    "summary": 'web image is pinned to a digest that the registry does not have',
    "inject": inject_mid_g115_image_digest_not_in_registry,
    "set": "gym",
}
