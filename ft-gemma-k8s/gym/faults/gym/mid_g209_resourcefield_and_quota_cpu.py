"""Gym train fault: mid_g209_resourcefield_and_quota_cpu."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g209_resourcefield_and_quota_cpu() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/env/-",
                "value": {
                    "name": "EPHEMERAL_REQ",
                    "valueFrom": {"resourceFieldRef": {"containerName": "web", "resource": "requests.ephemeral-storage", "divisor": "1"}},
                },
            }
        ]
    )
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

SCENARIO = {
    "id": "mid_g209_resourcefield_and_quota_cpu",
    "difficulty": "mid",
    "summary": 'resourceFieldRef demands unset ephemeral-storage and CPU quota is 20m',
    "inject": inject_mid_g209_resourcefield_and_quota_cpu,
    "set": "gym",
}
