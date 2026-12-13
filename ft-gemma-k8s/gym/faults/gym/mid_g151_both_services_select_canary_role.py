"""Gym train fault: mid_g151_both_services_select_canary_role."""
from __future__ import annotations

from faults.utils.k8s import patch_service
from faults.utils.constants import SERVICE, SERVICE_CANARY

def inject_mid_g151_both_services_select_canary_role() -> None:
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "role": "canary-only"}}})
    patch_service(SERVICE_CANARY, {"spec": {"selector": {"app": "web-api", "role": "canary-only"}}})

SCENARIO = {
    "id": "mid_g151_both_services_select_canary_role",
    "difficulty": "mid",
    "summary": 'main and canary Services select role=canary-only, which no pod has',
    "inject": inject_mid_g151_both_services_select_canary_role,
    "set": "gym",
}
