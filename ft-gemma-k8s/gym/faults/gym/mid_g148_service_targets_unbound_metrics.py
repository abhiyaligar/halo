"""Gym train fault: mid_g148_service_targets_unbound_metrics."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_service
from faults.utils.constants import NODE_PORT, SERVICE

def inject_mid_g148_service_targets_unbound_metrics() -> None:
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/spec/containers/0/ports/-", "value": {"name": "metrics", "containerPort": 9090}},
    ])
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "metrics", "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "mid_g148_service_targets_unbound_metrics",
    "difficulty": "mid",
    "summary": 'a metrics port 9090 is declared and the Service sends traffic there',
    "inject": inject_mid_g148_service_targets_unbound_metrics,
    "set": "gym",
}
