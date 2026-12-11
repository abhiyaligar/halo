"""Gym train fault: hard_g60_init_and_bad_probe."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_g60_init_and_bad_probe() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {
            "initContainers": [{
                "name": "bootstrap",
                "command": ["sh", "-c", "sleep 2; echo ok > /shared/ready"]
            }],
            "containers": [{
                "name": "web",
                "readinessProbe": {
                    "httpGet": {"path": "/readyz-missing", "port": "http"},
                    "initialDelaySeconds": 1, "periodSeconds": 2, "failureThreshold": 1
                }
            }]
        }}}
    })

SCENARIO = {
    "id": "hard_g60_init_and_bad_probe",
    "difficulty": "hard",
    "summary": 'Init sleeps 3s then web readiness path missing',
    "inject": inject_hard_g60_init_and_bad_probe,
    "set": "gym"
}
