"""Gym train fault: mid_g39_sidecar_bad_image."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g39_sidecar_bad_image() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "sidecar",
            "image": "nginx:sidecar-missing-tag",
            "imagePullPolicy": "Always"
        }]}}}
    })

SCENARIO = {
    "id": "mid_g39_sidecar_bad_image",
    "difficulty": "mid",
    "summary": 'Sidecar ImagePullBackOff blocks pod Ready',
    "inject": inject_mid_g39_sidecar_bad_image,
    "set": "gym"
}
