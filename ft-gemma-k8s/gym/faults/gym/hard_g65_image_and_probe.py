"""Gym train fault: hard_g65_image_and_probe."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_g65_image_and_probe() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "image": "nginx:registry-gone-train",
            "imagePullPolicy": "Always",
            "readinessProbe": {
                "httpGet": {"path": "/nope", "port": "http"},
                "initialDelaySeconds": 1, "periodSeconds": 2, "failureThreshold": 1
            }
        }]}}}
    })

SCENARIO = {
    "id": "hard_g65_image_and_probe",
    "difficulty": "hard",
    "summary": 'Bad image AND wrong readiness path (image dominates)',
    "inject": inject_hard_g65_image_and_probe,
    "set": "gym"
}
