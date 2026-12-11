"""Gym train fault: hard_g72_wrong_fs_group_and_conf."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_g72_wrong_fs_group_and_conf() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {
            "securityContext": {"fsGroup": 2000, "runAsNonRoot": True, "runAsUser": 2000},
            "containers": [{
                "name": "web",
                "securityContext": {"allowPrivilegeEscalation": False, "runAsUser": 2000}
            }]
        }}}
    })

SCENARIO = {
    "id": "hard_g72_wrong_fs_group_and_conf",
    "difficulty": "hard",
    "summary": 'fsGroup + readOnly conf + command runs as non-root',
    "inject": inject_hard_g72_wrong_fs_group_and_conf,
    "set": "gym"
}
