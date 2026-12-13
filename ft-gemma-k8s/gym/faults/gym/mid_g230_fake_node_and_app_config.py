"""Gym train fault: mid_g230_fake_node_and_app_config."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, kubectl
from faults.utils.constants import CONFIGMAP_APP, NAMESPACE

def inject_mid_g230_fake_node_and_app_config() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/nodeName",
                "value": "halo-no-such-worker",
            },
            {
                "op": "add",
                "path": "/spec/template/spec/tolerations",
                "value": [{"key": "halo", "operator": "Equal", "value": "block", "effect": "NoSchedule"}],
            }
        ]
    )
    kubectl("delete", "configmap", CONFIGMAP_APP, "-n", NAMESPACE, "--wait=false", "--ignore-not-found=true")
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/cm-gone": "app-config"}},
    ])

SCENARIO = {
    "id": "mid_g230_fake_node_and_app_config",
    "difficulty": "mid",
    "summary": 'nodeName is fake and app-config is deleted',
    "inject": inject_mid_g230_fake_node_and_app_config,
    "set": "gym",
}
