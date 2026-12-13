"""Gym train fault: mid_g177_kubectl_scale_zero."""
from __future__ import annotations

from faults.utils.k8s import kubectl
from faults.utils.constants import DEPLOYMENT, NAMESPACE

def inject_mid_g177_kubectl_scale_zero() -> None:
    kubectl("scale", "deployment", DEPLOYMENT, "-n", NAMESPACE, "--replicas=0", "--timeout=30s")

SCENARIO = {
    "id": "mid_g177_kubectl_scale_zero",
    "difficulty": "mid",
    "summary": 'kubectl scale sets replicas to 0',
    "inject": inject_mid_g177_kubectl_scale_zero,
    "set": "gym",
}
