"""Gym train fault: mid_g07_oom_web_tight_limit."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g07_oom_web_tight_limit() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "resources": {
                "requests": {"cpu": "50m", "memory": "8Mi"},
                "limits": {"cpu": "200m", "memory": "12Mi"}
            }
        }]}}}
    })

SCENARIO = {
    "id": "mid_g07_oom_web_tight_limit",
    "difficulty": "mid",
    "summary": 'Web memory limit 12Mi triggers OOMKilled under nginx',
    "inject": inject_mid_g07_oom_web_tight_limit,
    "set": "gym"
}
