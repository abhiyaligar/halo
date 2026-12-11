"""Eval fault: easy_03_service_selector."""
from __future__ import annotations
from faults.utils.k8s import patch_service
from faults.utils.constants import SERVICE

def inject_easy_03_service_selector() -> None:
    patch_service(SERVICE, {"spec": {"selector": {"app": "wrong-label"}}})

SCENARIO = {
    "id": "easy_03_service_selector",
    "difficulty": "easy",
    "summary": "Service selector does not match pod labels",
    "inject": inject_easy_03_service_selector,
    "set": "eval",
}

