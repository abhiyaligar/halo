"""Gym train fault: mid_g02_readiness_https_scheme."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g02_readiness_https_scheme() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "readinessProbe": {
                "httpGet": {"path": "/healthz", "port": "http", "scheme": "HTTPS"},
                "initialDelaySeconds": 1, "periodSeconds": 2, "failureThreshold": 1
            }
        }]}}}
    })

SCENARIO = {
    "id": "mid_g02_readiness_https_scheme",
    "difficulty": "mid",
    "summary": 'Readiness httpGet uses https against plain HTTP nginx',
    "inject": inject_mid_g02_readiness_https_scheme,
    "set": "gym"
}
