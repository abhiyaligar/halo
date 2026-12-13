"""Gym train fault: hard_g290_runtime_node_gpu."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g290_runtime_node_gpu() -> None:
    json_patch_deployment(
        [
            {"op": "add", "path": "/spec/template/spec/runtimeClassName", "value": "halo-missing-runtime"},
            {"op": "add", "path": "/spec/template/spec/priorityClassName", "value": "halo-missing-priority"}
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/nodeName",
                "value": "halo-no-such-worker",
            },
            {
                "op": "add",
                "path": "/spec/template/spec/tolerations",
                "value": [{"key": "halo", "operator": "Equal", "value": "block", "effect": "NoSchedule"}],
            }
        ]
    )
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

SCENARIO = {
    "id": "hard_g290_runtime_node_gpu",
    "difficulty": "hard",
    "summary": 'missing RuntimeClass, fake nodeName, and a GPU request cannot be satisfied together',
    "inject": inject_hard_g290_runtime_node_gpu,
    "set": "gym",
}
