"""Gym train fault: mid_g188_gpu_and_runtimeclass."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_mid_g188_gpu_and_runtimeclass() -> None:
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
    json_patch_deployment(
        [
            {"op": "add", "path": "/spec/template/spec/runtimeClassName", "value": "halo-missing-runtime"},
            {"op": "add", "path": "/spec/template/spec/priorityClassName", "value": "halo-missing-priority"}
        ]
    )

SCENARIO = {
    "id": "mid_g188_gpu_and_runtimeclass",
    "difficulty": "mid",
    "summary": 'GPU request and a missing RuntimeClass both make the pod unschedulable',
    "inject": inject_mid_g188_gpu_and_runtimeclass,
    "set": "gym",
}
