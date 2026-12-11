"""Gym train fault: mid_g01_liveness_missing_path."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g01_liveness_missing_path() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "livenessProbe": {
                "httpGet": {"path": "/livez-missing", "port": "http"},
                "initialDelaySeconds": 2, "periodSeconds": 2, "failureThreshold": 1
            }
        }]}}}
    })

SCENARIO = {
    "id": "mid_g01_liveness_missing_path",
    "difficulty": "mid",
    "summary": 'Liveness probe hits missing path (readiness still OK) → restart loop',
    "inject": inject_mid_g01_liveness_missing_path,
    "set": "gym"
}
