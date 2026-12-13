"""Gym train fault: mid_g226_nonroot_and_ipv6."""
from __future__ import annotations

import json
from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE
from faults.utils.nginx import replace_nginx_conf

def inject_mid_g226_nonroot_and_ipv6() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {"runAsNonRoot": True},
                "containers": [{"name": "web", "securityContext": {"runAsNonRoot": True, "allowPrivilegeEscalation": False}}]
            }}}
        }
    )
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
    "id": "mid_g226_nonroot_and_ipv6",
    "difficulty": "mid",
    "summary": 'runAsNonRoot rejects the image and nginx is also switched to IPv6-only',
    "inject": inject_mid_g226_nonroot_and_ipv6,
    "set": "gym",
}
