"""Gym train fault: hard_g399_sysctl_binary_app_cm."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, kubectl
from faults.utils.constants import CONFIGMAP_APP, NAMESPACE

def inject_hard_g399_sysctl_binary_app_cm() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/securityContext",
                "value": {"sysctls": [{"name": "kernel.msgmax", "value": "65536"}]},
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/volumeMounts/0",
                "value": {
                    "name": "nginx-conf",
                    "mountPath": "/usr/sbin/nginx",
                    "subPath": "default.conf",
                    "readOnly": True,
                },
            }
        ]
    )
    kubectl("delete", "configmap", CONFIGMAP_APP, "-n", NAMESPACE, "--wait=false", "--ignore-not-found=true")
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/cm-gone": "app-config"}},
    ])

SCENARIO = {
    "id": "hard_g399_sysctl_binary_app_cm",
    "difficulty": "hard",
    "summary": 'unsafe sysctl, binary masked, and app-config deleted',
    "inject": inject_hard_g399_sysctl_binary_app_cm,
    "set": "gym",
}
