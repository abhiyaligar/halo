"""Gym train fault: mid_g06_startup_probe_never."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g06_startup_probe_never() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "startupProbe": {
                "httpGet": {"path": "/startup-never", "port": "http"},
                "periodSeconds": 2, "failureThreshold": 30
            }
        }]}}}
    })

SCENARIO = {
    "id": "mid_g06_startup_probe_never",
    "difficulty": "mid",
    "summary": 'Startup probe path never succeeds → never becomes Ready',
    "inject": inject_mid_g06_startup_probe_never,
    "set": "gym"
}
