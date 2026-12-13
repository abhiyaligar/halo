"""Gym train fault: mid_g153_app_config_deleted."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, kubectl
from faults.utils.constants import CONFIGMAP_APP, NAMESPACE

def inject_mid_g153_app_config_deleted() -> None:
    kubectl("delete", "configmap", CONFIGMAP_APP, "-n", NAMESPACE, "--wait=false", "--ignore-not-found=true")
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/cm-gone": "app-config"}},
    ])

SCENARIO = {
    "id": "mid_g153_app_config_deleted",
    "difficulty": "mid",
    "summary": 'app-config ConfigMap is deleted and a rollout recreates the pod',
    "inject": inject_mid_g153_app_config_deleted,
    "set": "gym",
}
