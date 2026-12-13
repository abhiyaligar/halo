"""Gym train fault: mid_g169_nginx_allow_only_loopback."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g169_nginx_allow_only_loopback() -> None:
    conf = """
server {
  listen 80;
  location /healthz { allow 127.0.0.1; deny all; return 200 'ok'; }
  location / { allow 127.0.0.1; deny all; return 200 'ok'; }
}
"""
    indented = []
    indented.extend("    " + line if line else "" for line in conf.strip().splitlines())
    apply_yaml(
        f"apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: {CONFIGMAP_NGINX}\n  namespace: {NAMESPACE}\ndata:\n  default.conf: |\n"
        + "\n".join(indented)
    )
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "acl-loopback"}}}}})

SCENARIO = {
    "id": "mid_g169_nginx_allow_only_loopback",
    "difficulty": "mid",
    "summary": 'nginx allow/deny permits only 127.0.0.1, so kubelet and NodePort are refused',
    "inject": inject_mid_g169_nginx_allow_only_loopback,
    "set": "gym",
}
