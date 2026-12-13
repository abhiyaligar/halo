"""Gym train fault: mid_g172_nginx_user_directive_in_server."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g172_nginx_user_directive_in_server() -> None:
    conf = """
server {
  listen 80;
  user nobody;
  location / { return 200 'ok'; }
  location /healthz { return 200 'ok'; }
}
"""
    blob = conf.replace("nobody", "nobody")
    apply_yaml("apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: %s\n  namespace: %s\ndata:\n  default.conf: |\n%s\n" % (
        CONFIGMAP_NGINX,
        NAMESPACE,
        "\n".join("    " + ln for ln in blob.splitlines()),
    ))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "user-directive"}}}}})

SCENARIO = {
    "id": "mid_g172_nginx_user_directive_in_server",
    "difficulty": "mid",
    "summary": 'a user directive inside the server block makes nginx refuse the config',
    "inject": inject_mid_g172_nginx_user_directive_in_server,
    "set": "gym",
}
