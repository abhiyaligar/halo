"""Gym train fault: mid_g237_deadline_and_metrics."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment, patch_service
from faults.utils.constants import NODE_PORT, SERVICE
from faults.utils.nginx import replace_nginx_conf

def inject_mid_g237_deadline_and_metrics() -> None:
    # Distinct: nginx listens on 8080; containerPort stays 80; Service targets named port http.
    replace_nginx_conf(listen=8080, root_ok=True)
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "readinessProbe": {
                "httpGet": {"path": "/healthz", "port": 8080},
                "initialDelaySeconds": 1, "periodSeconds": 2, "failureThreshold": 1,
            },
            "livenessProbe": {
                "httpGet": {"path": "/healthz", "port": 8080},
                "initialDelaySeconds": 2, "periodSeconds": 3, "failureThreshold": 2,
            },
        }]}}}
    })
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "http", "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "mid_g237_deadline_and_metrics",
    "difficulty": "mid",
    "summary": "nginx listens 8080 with probes on 8080 but Service still targets named port http/80",
    "inject": inject_mid_g237_deadline_and_metrics,
    "set": "gym",
}
