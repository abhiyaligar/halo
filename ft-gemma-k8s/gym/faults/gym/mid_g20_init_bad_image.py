"""Gym train fault: mid_g20_init_bad_image."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g20_init_bad_image() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"initContainers": [{
            "name": "bootstrap",
            "image": "busybox:no-such-tag-init",
            "imagePullPolicy": "Always"
        }]}}}
    })

SCENARIO = {
    "id": "mid_g20_init_bad_image",
    "difficulty": "mid",
    "summary": 'Init container ImagePullBackOff',
    "inject": inject_mid_g20_init_bad_image,
    "set": "gym"
}
