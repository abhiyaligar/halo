"""Gym train fault: mid_g121_unsafe_sysctl_rejected."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g121_unsafe_sysctl_rejected() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/securityContext",
                "value": {"sysctls": [{"name": "kernel.msgmax", "value": "65536"}]},
            }
        ]
    )

SCENARIO = {
    "id": "mid_g121_unsafe_sysctl_rejected",
    "difficulty": "mid",
    "summary": 'pod sysctl kernel.msgmax is unsafe and the kubelet rejects the pod',
    "inject": inject_mid_g121_unsafe_sysctl_rejected,
    "set": "gym",
}
