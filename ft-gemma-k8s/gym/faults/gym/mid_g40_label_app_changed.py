"""Gym train fault: mid_g40_label_app_changed."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g40_label_app_changed() -> None:
    # Keep deploy selector stable via strategic? Changing template labels that are in
    # selector is blocked. Patch only non-selector label + service expects app=web-api.
    # Change tier and also patch service to require tier=frontend mismatch.
    from faults.utils.k8s import patch_service
    from faults.utils.constants import SERVICE
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "tier": "frontend"}}})

SCENARIO = {
    "id": "mid_g40_label_app_changed",
    "difficulty": "mid",
    "summary": 'Pod template app label drifted from Service selector',
    "inject": inject_mid_g40_label_app_changed,
    "set": "gym"
}
