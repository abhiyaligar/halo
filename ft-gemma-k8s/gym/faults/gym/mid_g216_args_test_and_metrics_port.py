"""Gym train fault: mid_g216_args_test_and_metrics_port."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment, patch_service
from faults.utils.constants import NODE_PORT, SERVICE

def inject_mid_g216_args_test_and_metrics_port() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "args": ["-t", "-c", "/etc/nginx/conf.d/default.conf"],
                    "workingDir": "/tmp",
                    "imagePullPolicy": "IfNotPresent"
                }]
            }}}
        }
    )
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/spec/containers/0/ports/-", "value": {"name": "metrics", "containerPort": 9090}},
    ])
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "metrics", "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "mid_g216_args_test_and_metrics_port",
    "difficulty": "mid",
    "summary": 'nginx -t exits and the Service targets the unbound metrics port',
    "inject": inject_mid_g216_args_test_and_metrics_port,
    "set": "gym",
}
