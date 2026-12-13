"""Gym train fault: hard_g375_nginx_t_upstream_secret."""
from __future__ import annotations

import json
from faults.utils.k8s import json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SECRET_APP

def inject_hard_g375_nginx_t_upstream_secret() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "exec": {"command": ["nginx", "-t", "-c", "/etc/nginx/conf.d/default.conf"]},
                    "timeoutSeconds": 2,
                    "periodSeconds": 3,
                    "failureThreshold": 1,
                    "initialDelaySeconds": 1,
                },
            }
        ]
    )
    conf = """
upstream dead {
  server 127.0.0.1:9;
}
server {
  listen 80;
  location /healthz { return 200 'ok'; }
  location / { proxy_pass http://dead; }
}
"""
    kubectl(
        "patch", "cm", CONFIGMAP_NGINX, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([{"op": "replace", "path": "/data/default.conf", "value": conf}]),
    )
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "upstream-dead"}}}}})
    kubectl("delete", "secret", SECRET_APP, "-n", NAMESPACE, "--wait=true", "--grace-period=0")
    patch_deployment({
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/secret-gone": "app-secret", "halo.fault/wave": "1"}}}}
    })

SCENARIO = {
    "id": "hard_g375_nginx_t_upstream_secret",
    "difficulty": "hard",
    "summary": 'nginx -t readiness, dead upstream, and app-secret deleted',
    "inject": inject_hard_g375_nginx_t_upstream_secret,
    "set": "gym",
}
