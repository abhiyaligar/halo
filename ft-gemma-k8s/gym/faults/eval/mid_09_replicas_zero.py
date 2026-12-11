"""Eval fault: mid_09_replicas_zero."""
from __future__ import annotations
from faults.utils.k8s import kubectl
from faults.utils.constants import NAMESPACE, DEPLOYMENT

def inject_mid_09_replicas_zero() -> None:
    kubectl("scale", "deploy", DEPLOYMENT, "-n", NAMESPACE, "--replicas=0")

SCENARIO = {
    "id": "mid_09_replicas_zero",
    "difficulty": "mid",
    "summary": "Deployment scaled to zero replicas",
    "inject": inject_mid_09_replicas_zero,
    "set": "eval",
}

