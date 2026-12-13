"""Gym train fault: mid_g218_liveness_sleep_and_paused."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_mid_g218_liveness_sleep_and_paused() -> None:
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
    "id": "mid_g218_liveness_sleep_and_paused",
    "difficulty": "mid",
    "summary": 'liveness exec sleeps past its timeout and the deployment is paused at 0 replicas',
    "inject": inject_mid_g218_liveness_sleep_and_paused,
    "set": "gym",
}
