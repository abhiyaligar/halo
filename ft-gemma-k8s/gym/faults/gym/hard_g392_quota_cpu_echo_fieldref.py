"""Gym train fault: hard_g392_quota_cpu_echo_fieldref."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g392_quota_cpu_echo_fieldref() -> None:
    apply_yaml(
        "apiVersion: v1\nkind: ResourceQuota\nmetadata:\n  name: prod-quota\n  namespace: "
        + NAMESPACE
        + "\nspec:\n  hard:\n    requests.cpu: 20m\n    limits.cpu: 50m\n"
    )
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "resources": {
                "requests": {"cpu": "40m", "memory": "64Mi"},
                "limits": {"cpu": "40m", "memory": "128Mi"},
            },
        }]}}}
    })
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/command",
                "value": ["echo", "halo"],
            }
        ]
    )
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
    "id": "hard_g392_quota_cpu_echo_fieldref",
    "difficulty": "hard",
    "summary": 'CPU quota, echo command, and missing label fieldRef',
    "inject": inject_hard_g392_quota_cpu_echo_fieldref,
    "set": "gym",
}
