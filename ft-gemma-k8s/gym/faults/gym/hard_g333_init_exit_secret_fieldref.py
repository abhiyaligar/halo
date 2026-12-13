"""Gym train fault: hard_g333_init_exit_secret_fieldref."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SECRET_APP

def inject_hard_g333_init_exit_secret_fieldref() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/initContainers/0/command",
                "value": ["sh", "-c", "echo init-failed; exit 3"],
            }
        ]
    )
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
    "id": "hard_g333_init_exit_secret_fieldref",
    "difficulty": "hard",
    "summary": 'init exits 3, app-secret is deleted, and a label fieldRef is missing',
    "inject": inject_hard_g333_init_exit_secret_fieldref,
    "set": "gym",
}
