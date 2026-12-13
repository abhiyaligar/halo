"""Gym train fault: hard_g296_init_never_app_cm_envfrom."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_APP, NAMESPACE

def inject_hard_g296_init_never_app_cm_envfrom() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "initContainers": [{
                    "name": "bootstrap",
                    "image": "nginx:init-never-local",
                    "imagePullPolicy": "Never",
                    "command": ["true"]
                }]
            }}}
        }
    )
    kubectl("delete", "configmap", CONFIGMAP_APP, "-n", NAMESPACE, "--wait=false", "--ignore-not-found=true")
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/cm-gone": "app-config"}},
    ])
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "envFrom": [
                        {"configMapRef": {"name": "app-config"}},
                        {"secretRef": {"name": "app-secret-v2", "optional": False}}
                    ]
                }]
            }}}
        }
    )

SCENARIO = {
    "id": "hard_g296_init_never_app_cm_envfrom",
    "difficulty": "hard",
    "summary": 'init image is Never-pull, app-config is deleted, and envFrom secret is missing',
    "inject": inject_hard_g296_init_never_app_cm_envfrom,
    "set": "gym",
}
