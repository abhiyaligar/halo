"""Gym train fault: hard_g66_oom_and_service_selector."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment, patch_service
from faults.utils.constants import SERVICE

def inject_hard_g66_oom_and_service_selector() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "resources": {
                "requests": {"cpu": "50m", "memory": "8Mi"},
                "limits": {"cpu": "200m", "memory": "12Mi"}
            }
        }]}}}
    })
    patch_service(SERVICE, {"spec": {"selector": {"app": "web"}}})

SCENARIO = {
    "id": "hard_g66_oom_and_service_selector",
    "difficulty": "hard",
    "summary": 'Tight OOM limit plus Service selector drift',
    "inject": inject_hard_g66_oom_and_service_selector,
    "set": "gym"
}
