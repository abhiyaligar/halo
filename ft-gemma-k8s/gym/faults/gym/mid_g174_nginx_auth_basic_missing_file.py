"""Gym train fault: mid_g174_nginx_auth_basic_missing_file."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g174_nginx_auth_basic_missing_file() -> None:
    conf = """
server {
  listen 80;
  location /healthz { return 200 'ok'; }
  location / {
    auth_basic "halo";
    auth_basic_user_file /etc/nginx/missing.htpasswd;
  }
}
"""
    data_lines = ["    " + ln for ln in conf.strip().splitlines()]
    manifest_lines = [
        "apiVersion: v1",
        "kind: ConfigMap",
        "metadata:",
        f"  name: {CONFIGMAP_NGINX}",
        f"  namespace: {NAMESPACE}",
        "data:",
        "  default.conf: |",
        *data_lines,
    ]
    apply_yaml("\n".join(manifest_lines))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "auth-basic"}}}}})

SCENARIO = {
    "id": "mid_g174_nginx_auth_basic_missing_file",
    "difficulty": "mid",
    "summary": 'location / enables auth_basic with a htpasswd file that is not in the image',
    "inject": inject_mid_g174_nginx_auth_basic_missing_file,
    "set": "gym",
}
