"""Gym train fault: mid_g21_nginx_listen_loopback."""
from __future__ import annotations
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE
from faults.utils.k8s import apply_yaml, patch_deployment
import time

def inject_mid_g21_nginx_listen_loopback() -> None:
    conf = """
server {
  listen 127.0.0.1:80;
  server_name _;
  location / {
    add_header Content-Type text/plain;
    return 200 'ok';
  }
  location /healthz {
    add_header Content-Type text/plain;
    return 200 'ok';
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
            "halo.fault/nginx": "listen-loopback"
        }}, "spec": {"containers": [{"name": "web"}]}}}
    })
    time.sleep(2)

SCENARIO = {
    "id": "mid_g21_nginx_listen_loopback",
    "difficulty": "mid",
    "summary": 'nginx listens only on 127.0.0.1 — probes pass, NodePort fails',
    "inject": inject_mid_g21_nginx_listen_loopback,
    "set": "gym"
}
