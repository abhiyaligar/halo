"""Eval fault: hard_04_init_and_probe."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment
from faults.utils.constants import BUSYBOX

def inject_hard_04_init_and_probe() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "initContainers": [
                            {
                                "name": "bootstrap",
                                "image": BUSYBOX,
                                "command": ["sh", "-c", "exit 1"],
                                "resources": {
                                    "requests": {"cpu": "10m", "memory": "16Mi"},
                                    "limits": {"cpu": "50m", "memory": "32Mi"},
                                },
                            }
                        ],
                        "containers": [
                            {
                                "name": "web",
                                "readinessProbe": {
                                    "httpGet": {"path": "/readyz", "port": "http"},
                                    "initialDelaySeconds": 1,
                                    "periodSeconds": 2,
                                    "failureThreshold": 1,
                                },
                            }
                        ],
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "hard_04_init_and_probe",
    "difficulty": "hard",
    "summary": "Init crash plus wrong readiness path",
    "inject": inject_hard_04_init_and_probe,
    "set": "eval",
}

