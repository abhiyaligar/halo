"""Gym train fault: mid_g176_paused_zero_bad_image."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g176_paused_zero_bad_image() -> None:
    patch_deployment(
        {
            "spec": {
                "replicas": 0,
                "paused": True,
                "progressDeadlineSeconds": 30,
                "template": {
                    "spec": {
                        "containers": [{
                            "name": "web",
                            "image": "nginx:paused-extra-missing",
                            "imagePullPolicy": "Always",
                        }]
                    }
                },
            }
        },
        recreate=False,
    )

SCENARIO = {
    "id": "mid_g176_paused_zero_bad_image",
    "difficulty": "mid",
    "summary": 'deployment is paused at 0 replicas with a missing image and a short progress deadline',
    "inject": inject_mid_g176_paused_zero_bad_image,
    "set": "gym",
}
