"""Gym train fault: mid_g221_nginx_test_probe_and_301."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g221_nginx_test_probe_and_301() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "exec": {"command": ["nginx", "-t", "-c", "/etc/nginx/conf.d/default.conf"]},
                    "timeoutSeconds": 2,
                    "periodSeconds": 3,
                    "failureThreshold": 1,
                    "initialDelaySeconds": 1,
                },
            }
        ]
    )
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
    "id": "mid_g221_nginx_test_probe_and_301",
    "difficulty": "mid",
    "summary": 'readiness runs nginx -t on the snippet and / redirects with 301',
    "inject": inject_mid_g221_nginx_test_probe_and_301,
    "set": "gym",
}
