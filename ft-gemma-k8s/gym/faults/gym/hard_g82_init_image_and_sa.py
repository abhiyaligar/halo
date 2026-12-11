"""Gym train fault: hard_g82_init_image_and_sa."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_g82_init_image_and_sa() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {
            "serviceAccountName": "ci-robot",
            "initContainers": [{
                "name": "bootstrap",
                "image": "busybox:init-missing",
                "imagePullPolicy": "Always"
            }],
            "containers": [{"name": "web"}]
        }}}
    })

SCENARIO = {
    "id": "hard_g82_init_image_and_sa",
    "difficulty": "hard",
    "summary": 'Init bad image + wrong ServiceAccount',
    "inject": inject_hard_g82_init_image_and_sa,
    "set": "gym"
}
