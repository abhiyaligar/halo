"""Gym train fault: hard_g61_sidecar_and_service_selector."""
from __future__ import annotations
import time
from faults.utils.k8s import patch_deployment, patch_service
from faults.utils.constants import SERVICE

def inject_hard_g61_sidecar_and_service_selector() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "sidecar", "command": ["sh", "-c", "exit 9"]
        }]}}}
    })
    time.sleep(1)
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "track": "stable"}}})

SCENARIO = {
    "id": "hard_g61_sidecar_and_service_selector",
    "difficulty": "hard",
    "summary": 'Sidecar crash + Service selector also wrong',
    "inject": inject_hard_g61_sidecar_and_service_selector,
    "set": "gym"
}
