"""Gym train fault: mid_g12_private_registry_no_pull_secret."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g12_private_registry_no_pull_secret() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "image": "ghcr.io/halo-bench/does-not-exist:v0",
            "imagePullPolicy": "Always"
        }]}}}
    })

SCENARIO = {
    "id": "mid_g12_private_registry_no_pull_secret",
    "difficulty": "mid",
    "summary": 'Image from fake private registry without imagePullSecrets',
    "inject": inject_mid_g12_private_registry_no_pull_secret,
    "set": "gym"
}
