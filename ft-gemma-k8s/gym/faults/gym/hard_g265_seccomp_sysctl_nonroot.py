"""Gym train fault: hard_g265_seccomp_sysctl_nonroot."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g265_seccomp_sysctl_nonroot() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {
                    "seccompProfile": {"type": "Localhost", "localhostProfile": "profiles/halo-missing.json"}
                },
                "containers": [{"name": "web"}]
            }}}
        }
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/securityContext",
                "value": {"sysctls": [{"name": "kernel.msgmax", "value": "65536"}]},
            }
        ]
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {"runAsNonRoot": True},
                "containers": [{"name": "web", "securityContext": {"runAsNonRoot": True, "allowPrivilegeEscalation": False}}]
            }}}
        }
    )

SCENARIO = {
    "id": "hard_g265_seccomp_sysctl_nonroot",
    "difficulty": "hard",
    "summary": 'seccomp profile, unsafe sysctl, and runAsNonRoot each independently reject the pod',
    "inject": inject_hard_g265_seccomp_sysctl_nonroot,
    "set": "gym",
}
