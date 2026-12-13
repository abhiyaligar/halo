"""Gym train fault: mid_g147_service_deleted."""
from __future__ import annotations

from faults.utils.k8s import kubectl
from faults.utils.constants import NAMESPACE, SERVICE

def inject_mid_g147_service_deleted() -> None:
    kubectl("delete", "svc", SERVICE, "-n", NAMESPACE, "--wait=true", "--ignore-not-found=true")

SCENARIO = {
    "id": "mid_g147_service_deleted",
    "difficulty": "mid",
    "summary": 'web-api-svc is deleted, so NodePort 30080 has nothing to accept',
    "inject": inject_mid_g147_service_deleted,
    "set": "gym",
}
