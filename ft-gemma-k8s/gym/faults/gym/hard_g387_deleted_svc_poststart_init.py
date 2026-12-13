"""Gym train fault: hard_g387_deleted_svc_poststart_init."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SERVICE

def inject_hard_g387_deleted_svc_poststart_init() -> None:
    kubectl("delete", "svc", SERVICE, "-n", NAMESPACE, "--wait=true", "--ignore-not-found=true")
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "lifecycle": {"postStart": {"exec": {"command": ["sh", "-c", "exit 1"]}}}
                }]
            }}}
        }
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/initContainers/0/command",
                "value": ["sh", "-c", "echo init-failed; exit 3"],
            }
        ]
    )

SCENARIO = {
    "id": "hard_g387_deleted_svc_poststart_init",
    "difficulty": "hard",
    "summary": 'Service deleted, postStart exits, and init exits 3',
    "inject": inject_hard_g387_deleted_svc_poststart_init,
    "set": "gym",
}
