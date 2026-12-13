"""Gym train fault: mid_g168_nginx_proxy_dead_upstream."""
from __future__ import annotations

import json
from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g168_nginx_proxy_dead_upstream() -> None:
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

SCENARIO = {
    "id": "mid_g168_nginx_proxy_dead_upstream",
    "difficulty": "mid",
    "summary": '/healthz is static 200 but / is proxy_pass to 127.0.0.1:9',
    "inject": inject_mid_g168_nginx_proxy_dead_upstream,
    "set": "gym",
}
