"""Gym train fault: hard_g84_deploy_selector_immutable_trap."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_g84_deploy_selector_immutable_trap() -> None:
    patch_deployment({
        "spec": {
            "replicas": 0,
            "template": {"spec": {"containers": [{
                "name": "web",
                "image": "nginx:zero-replicas-bad",
                "imagePullPolicy": "Always"
            }]}}
        }
    }, recreate=False)

SCENARIO = {
    "id": "hard_g84_deploy_selector_immutable_trap",
    "difficulty": "hard",
    "summary": 'Scale to 0 then leave bad pod template image (no pods)',
    "inject": inject_hard_g84_deploy_selector_immutable_trap,
    "set": "gym"
}
