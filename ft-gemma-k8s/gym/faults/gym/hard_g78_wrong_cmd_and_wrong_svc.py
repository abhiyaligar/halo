"""Gym train fault: hard_g78_wrong_cmd_and_wrong_svc."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment, patch_service
from faults.utils.constants import SERVICE

def inject_hard_g78_wrong_cmd_and_wrong_svc() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web", "command": ["sh", "-c", "exit 1"]
        }]}}}
    })
    patch_service(SERVICE, {"spec": {"selector": {"app": "payments"}}})

SCENARIO = {
    "id": "hard_g78_wrong_cmd_and_wrong_svc",
    "difficulty": "hard",
    "summary": 'Web command false + Service selector ghost',
    "inject": inject_hard_g78_wrong_cmd_and_wrong_svc,
    "set": "gym"
}
