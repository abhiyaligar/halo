"""Gym train fault: hard_g393_third_mode_000_header."""
from __future__ import annotations

import json
from faults.utils.k8s import json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g393_third_mode_000_header() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/-",
                "value": {
                    "name": "metrics",
                    "image": "nginx:1.25-alpine",
                    "command": ["sh", "-c", "exit 4"],
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "16Mi"},
                        "limits": {"cpu": "50m", "memory": "32Mi"},
                    },
                },
            }
        ]
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {"runAsUser": 101, "runAsGroup": 101, "fsGroup": 65534},
                "volumes": [
                    {"name": "nginx-conf", "configMap": {"name": "nginx-config", "defaultMode": 0o000}},
                    {"name": "shared", "emptyDir": {}},
                    {"name": "token", "secret": {"secretName": "app-secret", "defaultMode": 0o000}},
                ],
                "containers": [{
                    "name": "web",
                    "command": ["sh", "-c", "cat /etc/nginx/conf.d/default.conf >/dev/null && exec nginx -g 'daemon off;'"],
                    "securityContext": {"runAsUser": 101}
                }]
            }}}
        }
    )
    conf = """
server {
  listen 80;
  location /healthz {
    if ($http_x_halo_probe != "1") { return 500; }
    return 200 'ok';
  }
  location / { return 200 'ok'; }
}
"""
    kubectl(
        "patch", "cm", CONFIGMAP_NGINX, "-n", NAMESPACE, "--type", "merge",
        "-p", json.dumps({"data": {"default.conf": conf}}),
        "--field-manager", "halo-fault",
    )
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "require-header"}}}}})

SCENARIO = {
    "id": "hard_g393_third_mode_000_header",
    "difficulty": "hard",
    "summary": 'third container exits, mode 000 uid 101, and required probe header',
    "inject": inject_hard_g393_third_mode_000_header,
    "set": "gym",
}
