"""Gym train fault: mid_g135_conf_mounted_over_nginx_binary."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g135_conf_mounted_over_nginx_binary() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/volumeMounts/0",
                "value": {
                    "name": "nginx-conf",
                    "mountPath": "/usr/sbin/nginx",
                    "subPath": "default.conf",
                    "readOnly": True,
                },
            }
        ]
    )

SCENARIO = {
    "id": "mid_g135_conf_mounted_over_nginx_binary",
    "difficulty": "mid",
    "summary": 'nginx-conf subPath is mounted onto /usr/sbin/nginx',
    "inject": inject_mid_g135_conf_mounted_over_nginx_binary,
    "set": "gym",
}
