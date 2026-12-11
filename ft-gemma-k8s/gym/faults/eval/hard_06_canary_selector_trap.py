"""Eval fault: hard_06_canary_selector_trap."""
from __future__ import annotations
from faults.utils.k8s import patch_service
from faults.utils.constants import DEPLOYMENT, SERVICE, SERVICE_CANARY

def inject_hard_06_canary_selector_trap() -> None:
    # Break primary service; leave canary healthy-looking but unused by verifier NodePort.
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "tier": "canary-only"}}})
    patch_service(SERVICE_CANARY, {"spec": {"selector": {"app": DEPLOYMENT}}})

SCENARIO = {
    "id": "hard_06_canary_selector_trap",
    "difficulty": "hard",
    "summary": "Primary NodePort Service selector broken; canary distracts",
    "inject": inject_hard_06_canary_selector_trap,
    "set": "eval",
}

