"""Gym train fault: mid_g184_seccomp_and_hostpath."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_mid_g184_seccomp_and_hostpath() -> None:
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
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "missing-dir", "hostPath": {"path": "/var/lib/halo-missing-dir", "type": "Directory"}},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/volumeMounts/-",
                "value": {"name": "missing-dir", "mountPath": "/mnt/halo-missing"},
            }
        ]
    )

SCENARIO = {
    "id": "mid_g184_seccomp_and_hostpath",
    "difficulty": "mid",
    "summary": 'seccomp profile is missing and a hostPath directory mount is also missing',
    "inject": inject_mid_g184_seccomp_and_hostpath,
    "set": "gym",
}
