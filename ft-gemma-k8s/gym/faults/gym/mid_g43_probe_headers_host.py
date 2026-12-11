"""Gym train fault: mid_g43_probe_headers_host."""
from __future__ import annotations
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE
from faults.utils.k8s import apply_yaml, patch_deployment
import time

def inject_mid_g43_probe_headers_host() -> None:
    conf = """
server {
  listen 80;
  server_name real.local;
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
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "vhost"}},
                 "spec": {"containers": [{
            "name": "web",
            "readinessProbe": {
                "httpGet": {
                    "path": "/healthz", "port": "http",
                    "httpHeaders": [{"name": "Host", "value": "wrong.local"}]
                },
                "initialDelaySeconds": 1, "periodSeconds": 2, "failureThreshold": 1
            }
        }]}}}
    })
    time.sleep(2)

SCENARIO = {
    "id": "mid_g43_probe_headers_host",
    "difficulty": "mid",
    "summary": 'Readiness httpGet Host header for unknown virtual host → 404',
    "inject": inject_mid_g43_probe_headers_host,
    "set": "gym"
}
