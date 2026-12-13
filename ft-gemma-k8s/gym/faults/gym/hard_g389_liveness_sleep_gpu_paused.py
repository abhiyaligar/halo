"""Gym train fault: hard_g389_liveness_sleep_gpu_paused."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g389_liveness_sleep_gpu_paused() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/livenessProbe",
                "value": {
                    "exec": {"command": ["sleep", "30"]},
                    "timeoutSeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1,
                    "initialDelaySeconds": 2,
                    "successThreshold": 1,
                },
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

SCENARIO = {
    "id": "hard_g389_liveness_sleep_gpu_paused",
    "difficulty": "hard",
    "summary": 'liveness sleep timeout, GPU request, and paused bad image',
    "inject": inject_hard_g389_liveness_sleep_gpu_paused,
    "set": "gym",
}
