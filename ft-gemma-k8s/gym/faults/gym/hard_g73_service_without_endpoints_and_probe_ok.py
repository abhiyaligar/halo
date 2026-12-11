"""Gym train fault: hard_g73_service_without_endpoints_and_probe_ok."""
from __future__ import annotations
from faults.utils.k8s import patch_service
from faults.utils.constants import SERVICE

def inject_hard_g73_service_without_endpoints_and_probe_ok() -> None:
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "track": "blue"}}})

SCENARIO = {
    "id": "hard_g73_service_without_endpoints_and_probe_ok",
    "difficulty": "hard",
    "summary": 'Pod Ready locally but Service selects canary only',
    "inject": inject_hard_g73_service_without_endpoints_and_probe_ok,
    "set": "gym"
}
