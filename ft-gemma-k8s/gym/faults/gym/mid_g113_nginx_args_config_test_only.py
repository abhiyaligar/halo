"""Gym train fault: mid_g113_nginx_args_config_test_only."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g113_nginx_args_config_test_only() -> None:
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

SCENARIO = {
    "id": "mid_g113_nginx_args_config_test_only",
    "difficulty": "mid",
    "summary": 'web args run nginx -t on the snippet config and the container ends',
    "inject": inject_mid_g113_nginx_args_config_test_only,
    "set": "gym",
}
