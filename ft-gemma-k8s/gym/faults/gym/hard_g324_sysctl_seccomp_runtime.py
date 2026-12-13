"""Gym train fault: hard_g324_sysctl_seccomp_runtime."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g324_sysctl_seccomp_runtime() -> None:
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
                "securityContext": {
                    "seccompProfile": {"type": "Localhost", "localhostProfile": "profiles/halo-missing.json"}
                },
                "containers": [{"name": "web"}]
            }}}
        }
    )
    json_patch_deployment(
        [
            {"op": "add", "path": "/spec/template/spec/runtimeClassName", "value": "halo-missing-runtime"},
            {"op": "add", "path": "/spec/template/spec/priorityClassName", "value": "halo-missing-priority"}
        ]
    )

SCENARIO = {
    "id": "hard_g324_sysctl_seccomp_runtime",
    "difficulty": "hard",
    "summary": 'unsafe sysctl, missing seccomp profile, and missing RuntimeClass',
    "inject": inject_hard_g324_sysctl_seccomp_runtime,
    "set": "gym",
}
