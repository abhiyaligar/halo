"""Gym train fault: mid_g46_svc_selector_empty_app."""
from __future__ import annotations
from faults.utils.k8s import patch_service
from faults.utils.constants import SERVICE

def inject_mid_g46_svc_selector_empty_app() -> None:
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api-old"}}})

SCENARIO = {
    "id": "mid_g46_svc_selector_empty_app",
    "difficulty": "mid",
    "summary": 'Service selector app= empty-string-like ghost',
    "inject": inject_mid_g46_svc_selector_empty_app,
    "set": "gym"
}
