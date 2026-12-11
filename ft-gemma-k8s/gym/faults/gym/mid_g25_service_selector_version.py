"""Gym train fault: mid_g25_service_selector_version."""
from __future__ import annotations
from faults.utils.k8s import patch_service
from faults.utils.constants import SERVICE

def inject_mid_g25_service_selector_version() -> None:
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "version": "v2"}}})

SCENARIO = {
    "id": "mid_g25_service_selector_version",
    "difficulty": "mid",
    "summary": 'Service selector requires version=v2 label pods lack',
    "inject": inject_mid_g25_service_selector_version,
    "set": "gym"
}
