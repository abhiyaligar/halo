"""Gym train fault: mid_g34_unmount_nginx_conf."""
from __future__ import annotations
from faults.utils.k8s import json_patch_deployment

def inject_mid_g34_unmount_nginx_conf() -> None:
    # Drop nginx-conf mount (index 0 in baseline mounts)
    json_patch_deployment([{
        "op": "replace",
        "path": "/spec/template/spec/containers/0/volumeMounts",
        "value": [
            {"name": "shared", "mountPath": "/shared"},
            {"name": "token", "mountPath": "/var/run/secrets/app", "readOnly": True},
        ]
    }])

SCENARIO = {
    "id": "mid_g34_unmount_nginx_conf",
    "difficulty": "mid",
    "summary": 'Remove nginx-conf volumeMount → default server may not match probes',
    "inject": inject_mid_g34_unmount_nginx_conf,
    "set": "gym"
}
