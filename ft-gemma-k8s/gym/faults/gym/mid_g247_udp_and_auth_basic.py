"""Gym train fault: mid_g247_udp_and_auth_basic."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment, patch_service
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, NODE_PORT, SERVICE

def inject_mid_g247_udp_and_auth_basic() -> None:
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "http", "nodePort": NODE_PORT, "protocol": "UDP"
    }]}})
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
    "id": "mid_g247_udp_and_auth_basic",
    "difficulty": "mid",
    "summary": 'Service protocol is UDP and nginx auth_basic points at a missing file',
    "inject": inject_mid_g247_udp_and_auth_basic,
    "set": "gym",
}
