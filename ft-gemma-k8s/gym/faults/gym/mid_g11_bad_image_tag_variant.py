"""Gym train fault: mid_g11_bad_image_tag_variant."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g11_bad_image_tag_variant() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "image": "nginx:1.25-alpine-MISSING",
            "imagePullPolicy": "Always"
        }]}}}
    })

SCENARIO = {
    "id": "mid_g11_bad_image_tag_variant",
    "difficulty": "mid",
    "summary": 'Bad image tag nginx:1.25-alpine-MISSING',
    "inject": inject_mid_g11_bad_image_tag_variant,
    "set": "gym"
}
