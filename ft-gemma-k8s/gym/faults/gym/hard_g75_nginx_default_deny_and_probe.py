"""Gym train fault: hard_g75_nginx_default_deny_and_probe."""
from __future__ import annotations
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE
from faults.utils.k8s import apply_yaml, patch_deployment
import time

def inject_hard_g75_nginx_default_deny_and_probe() -> None:
    conf = """
server {
  listen 80;
  server_name _;
  location / {
    return 403;
  }
  location /healthz {
    return 403;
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
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "deny"}},
                 "spec": {"containers": [{"name": "web"}]}}}
    })
    time.sleep(2)

SCENARIO = {
    "id": "hard_g75_nginx_default_deny_and_probe",
    "difficulty": "hard",
    "summary": 'nginx deny all locations including healthz',
    "inject": inject_hard_g75_nginx_default_deny_and_probe,
    "set": "gym"
}
