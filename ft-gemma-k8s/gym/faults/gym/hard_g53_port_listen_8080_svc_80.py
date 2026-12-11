"""Gym train fault: hard_g53_port_listen_8080_svc_80."""
from __future__ import annotations
from faults.utils.nginx import replace_nginx_conf
from faults.utils.k8s import json_patch_deployment, patch_service
from faults.utils.constants import SERVICE, NODE_PORT

def inject_hard_g53_port_listen_8080_svc_80() -> None:
    replace_nginx_conf(listen=8080, restart=False)
    json_patch_deployment([
        {"op": "replace", "path": "/spec/template/spec/containers/0/ports",
         "value": [{"name": "http", "containerPort": 8080}]},
        {"op": "replace", "path": "/spec/template/spec/containers/0/readinessProbe",
         "value": {"httpGet": {"path": "/healthz", "port": 8080},
                   "initialDelaySeconds": 1, "periodSeconds": 2, "failureThreshold": 1}},
        {"op": "replace", "path": "/spec/template/spec/containers/0/livenessProbe",
         "value": {"httpGet": {"path": "/healthz", "port": 8080},
                   "initialDelaySeconds": 2, "periodSeconds": 3, "failureThreshold": 2}},
    ])
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": 80, "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "hard_g53_port_listen_8080_svc_80",
    "difficulty": "hard",
    "summary": 'Listen 8080 + probes on 8080 but Service still targets 80',
    "inject": inject_hard_g53_port_listen_8080_svc_80,
    "set": "gym"
}
