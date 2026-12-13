"""Gym train fault: mid_g110_readiness_gate_never_true."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g110_readiness_gate_never_true() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/readinessGates",
                "value": [{"conditionType": "halo.dev/dependencies-ready"}],
            }
        ]
    )

SCENARIO = {
    "id": "mid_g110_readiness_gate_never_true",
    "difficulty": "mid",
    "summary": 'pod readinessGates require halo.dev/dependencies-ready, which nobody sets',
    "inject": inject_mid_g110_readiness_gate_never_true,
    "set": "gym",
}
