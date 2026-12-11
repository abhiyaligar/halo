"""Gym train fault: mid_g23_nginx_health_500."""
from __future__ import annotations
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE
from faults.utils.k8s import apply_yaml, patch_deployment
import time

def inject_mid_g23_nginx_health_500() -> None:
    conf = """
server {
  listen 80;
  server_name _;
  location / {
    add_header Content-Type text/plain;
    return 200 'ok';
  }
  location /healthz {
    return 500 'unhealthy';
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
        "spec": {"template": {"metadata": {"annotations": {
            "halo.fault/nginx": "health-500"
        }}, "spec": {"containers": [{"name": "web"}]}}}
    })
    time.sleep(2)

SCENARIO = {
    "id": "mid_g23_nginx_health_500",
    "difficulty": "mid",
    "summary": 'nginx /healthz returns 500 → readiness fails',
    "inject": inject_mid_g23_nginx_health_500,
    "set": "gym"
}
