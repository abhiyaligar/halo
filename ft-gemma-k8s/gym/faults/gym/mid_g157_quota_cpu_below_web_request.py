"""Gym train fault: mid_g157_quota_cpu_below_web_request."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g157_quota_cpu_below_web_request() -> None:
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
    "id": "mid_g157_quota_cpu_below_web_request",
    "difficulty": "mid",
    "summary": 'quota requests.cpu is 20m while the rolled web container requests 40m',
    "inject": inject_mid_g157_quota_cpu_below_web_request,
    "set": "gym",
}
