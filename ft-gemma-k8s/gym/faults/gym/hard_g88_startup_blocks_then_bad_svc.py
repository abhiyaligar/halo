"""Gym train fault: hard_g88_startup_blocks_then_bad_svc."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment, patch_service
from faults.utils.constants import SERVICE

def inject_hard_g88_startup_blocks_then_bad_svc() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "startupProbe": {
                "httpGet": {"path": "/never-start", "port": "http"},
                "periodSeconds": 2, "failureThreshold": 60
            }
        }]}}}
    })
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api-v2"}}})

SCENARIO = {
    "id": "hard_g88_startup_blocks_then_bad_svc",
    "difficulty": "hard",
    "summary": 'Startup probe fails forever + Service selector wrong',
    "inject": inject_hard_g88_startup_blocks_then_bad_svc,
    "set": "gym"
}
