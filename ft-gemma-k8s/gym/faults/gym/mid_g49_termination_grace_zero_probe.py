"""Gym train fault: mid_g49_termination_grace_zero_probe."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g49_termination_grace_zero_probe() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {
            "terminationGracePeriodSeconds": 1,
            "containers": [{
                "name": "web",
                "livenessProbe": {
                    "httpGet": {"path": "/nope", "port": "http"},
                    "initialDelaySeconds": 1, "periodSeconds": 1, "failureThreshold": 1
                }
            }]
        }}}
    })

SCENARIO = {
    "id": "mid_g49_termination_grace_zero_probe",
    "difficulty": "mid",
    "summary": 'Aggressive liveness + terminationGracePeriodSeconds 1 churn',
    "inject": inject_mid_g49_termination_grace_zero_probe,
    "set": "gym"
}
