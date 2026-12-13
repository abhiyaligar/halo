"""Gym train fault: hard_g286_app_cm_secret_fieldref."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_APP, NAMESPACE, SECRET_APP

def inject_hard_g286_app_cm_secret_fieldref() -> None:
    kubectl("delete", "configmap", CONFIGMAP_APP, "-n", NAMESPACE, "--wait=false", "--ignore-not-found=true")
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/cm-gone": "app-config"}},
    ])
    kubectl("delete", "secret", SECRET_APP, "-n", NAMESPACE, "--wait=true", "--grace-period=0")
    patch_deployment({
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/secret-gone": "app-secret", "halo.fault/wave": "1"}}}}
    })
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/env/-",
                "value": {
                    "name": "POD_TRACK",
                    "valueFrom": {"fieldRef": {"fieldPath": "metadata.labels['halo.dev/track']", "apiVersion": "v1"}},
                },
            }
        ]
    )

SCENARIO = {
    "id": "hard_g286_app_cm_secret_fieldref",
    "difficulty": "hard",
    "summary": 'app-config is deleted, the secret is deleted, and a label fieldRef is also missing',
    "inject": inject_hard_g286_app_cm_secret_fieldref,
    "set": "gym",
}
