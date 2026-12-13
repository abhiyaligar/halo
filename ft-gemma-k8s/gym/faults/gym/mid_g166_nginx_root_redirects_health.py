"""Gym train fault: mid_g166_nginx_root_redirects_health."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g166_nginx_root_redirects_health() -> None:
    head = "server {\n  listen 80;\n"
    body = "  location /healthz { return 200 'ok'; }\n  location / { return 301 /healthz; }\n"
    tail = "}\n"
    conf = head + body + tail
    apply_yaml(f"""
apiVersion: v1
kind: ConfigMap
metadata:
  name: {CONFIGMAP_NGINX}
  namespace: {NAMESPACE}
data:
  default.conf: |
{chr(10).join("    " + ln if ln else "" for ln in conf.splitlines())}
""")
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/nginx": "return-301"}},
    ])

SCENARIO = {
    "id": "mid_g166_nginx_root_redirects_health",
    "difficulty": "mid",
    "summary": 'nginx returns 301 from / to /healthz',
    "inject": inject_mid_g166_nginx_root_redirects_health,
    "set": "gym",
}
