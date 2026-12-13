"""Gym train fault: hard_g365_gates_paused_digest."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g365_gates_paused_digest() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/readinessGates",
                "value": [{"conditionType": "halo.dev/dependencies-ready"}],
            }
        ]
    )
    patch_deployment(
        {
            "spec": {
                "replicas": 0,
                "paused": True,
                "progressDeadlineSeconds": 30,
                "template": {
                    "spec": {
                        "containers": [{
                            "name": "web",
                            "image": "nginx:paused-extra-missing",
                            "imagePullPolicy": "Always",
                        }]
                    }
                },
            }
        },
        recreate=False,
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/image",
                "value": "nginx@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/imagePullPolicy",
                "value": "Always",
            }
        ]
    )

SCENARIO = {
    "id": "hard_g365_gates_paused_digest",
    "difficulty": "hard",
    "summary": 'readiness gate, paused zero replicas, and a bad digest',
    "inject": inject_hard_g365_gates_paused_digest,
    "set": "gym",
}
