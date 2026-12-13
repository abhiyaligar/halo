"""Gym train fault: hard_g342_digest_never_sidecar."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g342_digest_never_sidecar() -> None:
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
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "sidecar",
                    "image": "busybox:sidecar-never-local",
                    "imagePullPolicy": "Never",
                    "command": ["true"]
                }]
            }}}
        }
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "image": "nginx:1.25-alpine-not-present-locally",
                    "imagePullPolicy": "Never"
                }]
            }}}
        }
    )

SCENARIO = {
    "id": "hard_g342_digest_never_sidecar",
    "difficulty": "hard",
    "summary": 'web digest cannot be pulled and sidecar imagePullPolicy is Never',
    "inject": inject_hard_g342_digest_never_sidecar,
    "set": "gym",
}
