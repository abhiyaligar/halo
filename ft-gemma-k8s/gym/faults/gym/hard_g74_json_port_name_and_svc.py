"""Gym train fault: hard_g74_json_port_name_and_svc."""
from __future__ import annotations
from faults.utils.k8s import json_patch_deployment, patch_service
from faults.utils.constants import SERVICE, NODE_PORT

def inject_hard_g74_json_port_name_and_svc() -> None:
    json_patch_deployment([
        {"op": "replace", "path": "/spec/template/spec/containers/0/ports",
         "value": [{"name": "http-alt", "containerPort": 80}]},
        {"op": "replace", "path": "/spec/template/spec/containers/0/readinessProbe",
         "value": {"httpGet": {"path": "/healthz", "port": "http-alt"},
                   "initialDelaySeconds": 1, "periodSeconds": 2, "failureThreshold": 1}},
        {"op": "replace", "path": "/spec/template/spec/containers/0/livenessProbe",
         "value": {"httpGet": {"path": "/healthz", "port": "http-alt"},
                   "initialDelaySeconds": 2, "periodSeconds": 3, "failureThreshold": 2}},
    ])
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "http", "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "hard_g74_json_port_name_and_svc",
    "difficulty": "hard",
    "summary": 'Rename container port to http-alt; Service still targetPort http',
    "inject": inject_hard_g74_json_port_name_and_svc,
    "set": "gym"
}
