"""Gym train fault: hard_g251_quota_pods_image_digest_selector."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SERVICE

def inject_hard_g251_quota_pods_image_digest_selector() -> None:
    manifest = "\n".join([
        "apiVersion: v1",
        "kind: ResourceQuota",
        "metadata:",
        "  name: prod-quota",
        f"  namespace: {NAMESPACE}",
        "spec:",
        "  hard:",
        '    pods: "0"',
    ])
    apply_yaml(manifest)
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/quota": "pods-0"}}}}})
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
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([{"op": "remove", "path": "/spec/selector"}]),
    )

SCENARIO = {
    "id": "hard_g251_quota_pods_image_digest_selector",
    "difficulty": "hard",
    "summary": 'pods quota is 0, the template digest cannot be pulled, and the Service selector is removed',
    "inject": inject_hard_g251_quota_pods_image_digest_selector,
    "set": "gym",
}
