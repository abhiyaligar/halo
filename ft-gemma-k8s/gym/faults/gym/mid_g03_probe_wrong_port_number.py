"""Gym train fault: mid_g03_probe_wrong_port_number."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g03_probe_wrong_port_number() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "readinessProbe": {
                "httpGet": {"path": "/healthz", "port": 8080},
                "initialDelaySeconds": 1, "periodSeconds": 2, "failureThreshold": 1
            },
            "livenessProbe": {
                "httpGet": {"path": "/healthz", "port": 8080},
                "initialDelaySeconds": 3, "periodSeconds": 3, "failureThreshold": 2
            }
        }]}}}
    })

SCENARIO = {
    "id": "mid_g03_probe_wrong_port_number",
    "difficulty": "mid",
    "summary": 'Readiness/liveness probe port 8080 while app listens on 80',
    "inject": inject_mid_g03_probe_wrong_port_number,
    "set": "gym"
}
