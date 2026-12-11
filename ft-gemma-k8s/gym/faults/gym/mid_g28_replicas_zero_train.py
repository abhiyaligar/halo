"""Gym train fault: mid_g28_replicas_zero_train."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g28_replicas_zero_train() -> None:
    patch_deployment({"spec": {"replicas": 0}}, recreate=False)

SCENARIO = {
    "id": "mid_g28_replicas_zero_train",
    "difficulty": "mid",
    "summary": 'replicas set to 0 (train variant)',
    "inject": inject_mid_g28_replicas_zero_train,
    "set": "gym"
}
