"""Gym train fault: hard_g259_ratio_gpu_ephemeral."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g259_ratio_gpu_ephemeral() -> None:
    apply_yaml(
        f"apiVersion: v1\nkind: LimitRange\nmetadata:\n  name: ratio\n  namespace: {NAMESPACE}\n"
        "spec:\n  limits:\n    - type: Container\n      maxLimitRequestRatio:\n        memory: 1\n        cpu: 1\n"
    )
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "resources": {
                "requests": {"cpu": "50m", "memory": "64Mi"},
                "limits": {"cpu": "200m", "memory": "128Mi"},
            },
        }]}}}
    })
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "resources": {
                        "requests": {"cpu": "50m", "memory": "64Mi", "nvidia.com/gpu": "1"},
                        "limits": {"cpu": "200m", "memory": "128Mi", "nvidia.com/gpu": "1"}
                    }
                }]
            }}}
        }
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "sidecar",
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "16Mi", "ephemeral-storage": "10Ti"},
                        "limits": {"cpu": "50m", "memory": "32Mi", "ephemeral-storage": "10Ti"}
                    }
                }]
            }}}
        }
    )

SCENARIO = {
    "id": "hard_g259_ratio_gpu_ephemeral",
    "difficulty": "hard",
    "summary": 'limit/request ratio is illegal, a GPU is requested, and ephemeral-storage is 10Ti',
    "inject": inject_hard_g259_ratio_gpu_ephemeral,
    "set": "gym",
}
