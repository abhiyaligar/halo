"""Gym train fault: mid_g219_sidecar_hooks_and_secret_gone."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SECRET_APP

def inject_mid_g219_sidecar_hooks_and_secret_gone() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/1/lifecycle",
                "value": {
                    "postStart": {"exec": {"command": ["sh", "-c", "exit 7"]}},
                    "preStop": {"httpGet": {"path": "/", "port": 1, "scheme": "HTTP"}},
                },
            }
        ]
    )
    kubectl("delete", "secret", SECRET_APP, "-n", NAMESPACE, "--wait=true", "--grace-period=0")
    patch_deployment({
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/secret-gone": "app-secret", "halo.fault/wave": "1"}}}}
    })

SCENARIO = {
    "id": "mid_g219_sidecar_hooks_and_secret_gone",
    "difficulty": "mid",
    "summary": 'sidecar lifecycle hooks fail and app-secret is deleted',
    "inject": inject_mid_g219_sidecar_hooks_and_secret_gone,
    "set": "gym",
}
