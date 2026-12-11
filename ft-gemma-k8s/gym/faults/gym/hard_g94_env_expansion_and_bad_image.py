"""Gym train fault: hard_g94_env_expansion_and_bad_image."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_g94_env_expansion_and_bad_image() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "sidecar",
            "image": "busybox:not-real-sidecar",
            "imagePullPolicy": "Always",
            "command": ["sleep", "3600"]
        }]}}}
    })

SCENARIO = {
    "id": "hard_g94_env_expansion_and_bad_image",
    "difficulty": "hard",
    "summary": 'Optional env + bad image on sidecar, web OK but pod not Ready',
    "inject": inject_hard_g94_env_expansion_and_bad_image,
    "set": "gym"
}
