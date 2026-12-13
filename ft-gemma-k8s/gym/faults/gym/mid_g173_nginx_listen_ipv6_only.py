"""Gym train fault: mid_g173_nginx_listen_ipv6_only."""
from __future__ import annotations

import json
from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE
from faults.utils.nginx import replace_nginx_conf

def inject_mid_g173_nginx_listen_ipv6_only() -> None:
    replace_nginx_conf(listen=80, health_path="/healthz", restart=False)
    conf = """
server {
  listen [::]:80 ipv6only=on;
  location / { return 200 'ok'; }
  location /healthz { return 200 'ok'; }
}
"""
    kubectl(
        "patch", "cm", CONFIGMAP_NGINX, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([{"op": "replace", "path": "/data/default.conf", "value": conf}]),
    )
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "ipv6-only"}}}}})

SCENARIO = {
    "id": "mid_g173_nginx_listen_ipv6_only",
    "difficulty": "mid",
    "summary": 'after a stock rewrite, default.conf is replaced with listen [::]:80 ipv6only=on',
    "inject": inject_mid_g173_nginx_listen_ipv6_only,
    "set": "gym",
}
