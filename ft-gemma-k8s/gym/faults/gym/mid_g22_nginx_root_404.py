"""Gym train fault: mid_g22_nginx_root_404."""
from __future__ import annotations
from faults.utils.nginx import replace_nginx_conf

def inject_mid_g22_nginx_root_404() -> None:
    # health ok, root not 200
    from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE
    from faults.utils.k8s import apply_yaml, patch_deployment
    import time
    conf = """
server {
  listen 80;
  server_name _;
  location / {
    return 404 'missing';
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
            "halo.fault/nginx": "root-404"
        }}, "spec": {"containers": [{"name": "web"}]}}}
    })
    time.sleep(2)

SCENARIO = {
    "id": "mid_g22_nginx_root_404",
    "difficulty": "mid",
    "summary": 'nginx / returns 404 while /healthz stays 200 → Ready but HTTP fail',
    "inject": inject_mid_g22_nginx_root_404,
    "set": "gym"
}
