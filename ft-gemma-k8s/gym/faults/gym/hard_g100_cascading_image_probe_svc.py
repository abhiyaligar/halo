"""Gym train fault: hard_g100_cascading_image_probe_svc."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment, patch_service
from faults.utils.constants import SERVICE, NODE_PORT

def inject_hard_g100_cascading_image_probe_svc() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "image": "nginx:cascadia-missing",
            "imagePullPolicy": "Always",
            "readinessProbe": {
                "httpGet": {"path": "/cascadia", "port": "http"},
                "initialDelaySeconds": 1, "periodSeconds": 2, "failureThreshold": 1
            }
        }]}}}
    })
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": 9090, "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "hard_g100_cascading_image_probe_svc",
    "difficulty": "hard",
    "summary": 'Bad image + readiness path + Service targetPort all wrong',
    "inject": inject_hard_g100_cascading_image_probe_svc,
    "set": "gym"
}
