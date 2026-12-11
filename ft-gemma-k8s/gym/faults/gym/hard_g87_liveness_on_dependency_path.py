"""Gym train fault: hard_g87_liveness_on_dependency_path."""
from __future__ import annotations
from faults.utils.nginx import replace_nginx_conf
from faults.utils.k8s import patch_deployment

def inject_hard_g87_liveness_on_dependency_path() -> None:
    replace_nginx_conf(listen=80, root_ok=False, restart=True)
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "livenessProbe": {
                "httpGet": {"path": "/", "port": "http"},
                "initialDelaySeconds": 2, "periodSeconds": 2, "failureThreshold": 1
            },
            "readinessProbe": {
                "httpGet": {"path": "/healthz", "port": "http"},
                "initialDelaySeconds": 1, "periodSeconds": 2, "failureThreshold": 1
            }
        }]}}}
    })

SCENARIO = {
    "id": "hard_g87_liveness_on_dependency_path",
    "difficulty": "hard",
    "summary": 'Liveness on / which we set to 500; readiness on /healthz ok → restart storm',
    "inject": inject_hard_g87_liveness_on_dependency_path,
    "set": "gym"
}
