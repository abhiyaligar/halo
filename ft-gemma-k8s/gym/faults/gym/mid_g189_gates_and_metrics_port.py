"""Gym train fault: mid_g189_gates_and_metrics_port."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_service
from faults.utils.constants import NODE_PORT, SERVICE

def inject_mid_g189_gates_and_metrics_port() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/readinessGates",
                "value": [{"conditionType": "halo.dev/dependencies-ready"}],
            }
        ]
    )
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/spec/containers/0/ports/-", "value": {"name": "metrics", "containerPort": 9090}},
    ])
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "metrics", "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "mid_g189_gates_and_metrics_port",
    "difficulty": "mid",
    "summary": 'readiness gates stay false and the Service targets an unbound metrics port',
    "inject": inject_mid_g189_gates_and_metrics_port,
    "set": "gym",
}
