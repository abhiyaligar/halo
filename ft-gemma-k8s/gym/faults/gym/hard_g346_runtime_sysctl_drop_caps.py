"""Gym train fault: hard_g346_runtime_sysctl_drop_caps."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g346_runtime_sysctl_drop_caps() -> None:
    json_patch_deployment(
        [
            {"op": "add", "path": "/spec/template/spec/runtimeClassName", "value": "halo-missing-runtime"},
            {"op": "add", "path": "/spec/template/spec/priorityClassName", "value": "halo-missing-priority"}
        ]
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
                "securityContext": {"runAsUser": 101, "runAsGroup": 101, "fsGroup": 101},
                "containers": [{
                    "name": "web",
                    "securityContext": {
                        "runAsUser": 101,
                        "allowPrivilegeEscalation": False,
                        "capabilities": {"drop": ["ALL"]}
                    }
                }]
            }}}
        }
    )

SCENARIO = {
    "id": "hard_g346_runtime_sysctl_drop_caps",
    "difficulty": "hard",
    "summary": 'missing RuntimeClass, unsafe sysctl, and dropped capabilities',
    "inject": inject_hard_g346_runtime_sysctl_drop_caps,
    "set": "gym",
}
