"""Eval fault: hard_01_port_and_probe."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment, json_patch_deployment, patch_service
from faults.utils.nginx import replace_nginx_conf
from faults.utils.constants import SERVICE, NODE_PORT

def inject_hard_01_port_and_probe() -> None:
    # ConfigMap only (no restart); JSON patch replaces ports/probes in one revise.
    # Strategic merge cannot change containerPort: merge key is the number, so
    # 80→8080 with name "http" adds a second port and admission rejects duplicates.
    replace_nginx_conf(listen=8080, restart=False)
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/ports",
                "value": [{"name": "http", "containerPort": 8080}],
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "httpGet": {"path": "/healthz", "port": 80},
                    "initialDelaySeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1,
                },
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/livenessProbe",
                "value": {
                    "httpGet": {"path": "/healthz", "port": 80},
                    "initialDelaySeconds": 2,
                    "periodSeconds": 3,
                    "failureThreshold": 2,
                },
            },
        ]
    )
    patch_service(
        SERVICE,
        {"spec": {"ports": [{"name": "http", "port": 80, "targetPort": 80, "nodePort": NODE_PORT}]}},
    )

SCENARIO = {
    "id": "hard_01_port_and_probe",
    "difficulty": "hard",
    "summary": "Listen port, containerPort, probes, and Service disagree",
    "inject": inject_hard_01_port_and_probe,
    "set": "eval",
}

