"""Gym train fault: mid_g35_bad_subpath_mount."""
from __future__ import annotations
from faults.utils.k8s import json_patch_deployment

def inject_mid_g35_bad_subpath_mount() -> None:
    json_patch_deployment([{
        "op": "replace",
        "path": "/spec/template/spec/containers/0/volumeMounts",
        "value": [
            {"name": "nginx-conf", "mountPath": "/etc/nginx/conf.d/default.conf",
             "subPath": "nope.conf", "readOnly": True},
            {"name": "shared", "mountPath": "/shared"},
            {"name": "token", "mountPath": "/var/run/secrets/app", "readOnly": True},
        ]
    }])

SCENARIO = {
    "id": "mid_g35_bad_subpath_mount",
    "difficulty": "mid",
    "summary": 'volumeMount subPath to missing key → container start error',
    "inject": inject_mid_g35_bad_subpath_mount,
    "set": "gym"
}
