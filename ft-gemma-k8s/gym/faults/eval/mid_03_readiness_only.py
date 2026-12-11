"""Eval fault: mid_03_readiness_only."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_03_readiness_only() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "readinessProbe": {
                                    "httpGet": {"path": "/not-ready", "port": "http"},
                                    "initialDelaySeconds": 1,
                                    "periodSeconds": 2,
                                    "failureThreshold": 1,
                                },
                            }
                        ]
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "mid_03_readiness_only",
    "difficulty": "mid",
    "summary": "Only readiness fails; pod never Ready",
    "inject": inject_mid_03_readiness_only,
    "set": "eval",
}

