"""Gym train fault: mid_g31_readonly_rootfs."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g31_readonly_rootfs() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "securityContext": {"readOnlyRootFilesystem": True}
        }]}}}
    })

SCENARIO = {
    "id": "mid_g31_readonly_rootfs",
    "difficulty": "mid",
    "summary": 'readOnlyRootFilesystem true breaks nginx temp writes',
    "inject": inject_mid_g31_readonly_rootfs,
    "set": "gym"
}
