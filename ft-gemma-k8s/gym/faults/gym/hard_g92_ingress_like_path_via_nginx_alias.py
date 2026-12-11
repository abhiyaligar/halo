"""Gym train fault: hard_g92_ingress_like_path_via_nginx_alias."""
from __future__ import annotations
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE
from faults.utils.k8s import apply_yaml, patch_deployment
import time

def inject_hard_g92_ingress_like_path_via_nginx_alias() -> None:
    conf = """
server {
  listen 80;
  server_name _;
  location /api/ {
    add_header Content-Type text/plain;
    return 200 'ok';
  }
  location /healthz {
    add_header Content-Type text/plain;
    return 200 'ok';
  }
  location / {
    return 404;
  }
}
"""
    body = "\n".join("    " + ln if ln else "" for ln in conf.strip("\n").splitlines())
    apply_yaml(f"""
apiVersion: v1
kind: ConfigMap
metadata:
  name: {CONFIGMAP_NGINX}
  namespace: {NAMESPACE}
data:
  default.conf: |
{body}
""")
    patch_deployment({
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "api-only"}},
                 "spec": {"containers": [{"name": "web"}]}}}
    })
    time.sleep(2)

SCENARIO = {
    "id": "hard_g92_ingress_like_path_via_nginx_alias",
    "difficulty": "hard",
    "summary": 'nginx only serves /api not / — verifier hits /',
    "inject": inject_hard_g92_ingress_like_path_via_nginx_alias,
    "set": "gym"
}
