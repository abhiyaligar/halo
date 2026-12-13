"""Gym train fault: mid_g146_service_rewritten_clusterip."""
from __future__ import annotations

import json
from faults.utils.k8s import kubectl
from faults.utils.constants import NAMESPACE, SERVICE

def inject_mid_g146_service_rewritten_clusterip() -> None:
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([
            {"op": "replace", "path": "/spec/type", "value": "ClusterIP"},
            {"op": "replace", "path": "/spec/ports", "value": [{"name": "http", "port": 80, "targetPort": "http"}]},
        ]),
    )

SCENARIO = {
    "id": "mid_g146_service_rewritten_clusterip",
    "difficulty": "mid",
    "summary": 'Service type is replaced with ClusterIP and the nodePort is dropped',
    "inject": inject_mid_g146_service_rewritten_clusterip,
    "set": "gym",
}
