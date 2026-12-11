"""Eval fault: mid_02_probe_path."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_02_probe_path() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "readinessProbe": {
                                    "httpGet": {"path": "/does-not-exist", "port": "http"},
                                    "initialDelaySeconds": 1,
                                    "periodSeconds": 2,
                                    "failureThreshold": 1,
                                },
                                "livenessProbe": {
                                    "httpGet": {"path": "/does-not-exist", "port": "http"},
                                    "initialDelaySeconds": 3,
                                    "periodSeconds": 3,
                                    "failureThreshold": 2,
                                },
                            }
                        ]
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "mid_02_probe_path",
    "difficulty": "mid",
    "summary": "Readiness and liveness probes hit a missing path",
    "inject": inject_mid_02_probe_path,
    "set": "eval",
}

