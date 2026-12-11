"""Gym train fault: mid_g42_image_pull_policy_always_bad."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g42_image_pull_policy_always_bad() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "image": "nginx@sha256:0000000000000000000000000000000000000000000000000000000000000001",
            "imagePullPolicy": "Always"
        }]}}}
    })

SCENARIO = {
    "id": "mid_g42_image_pull_policy_always_bad",
    "difficulty": "mid",
    "summary": 'Always pull nonexistent digest-like tag',
    "inject": inject_mid_g42_image_pull_policy_always_bad,
    "set": "gym"
}
