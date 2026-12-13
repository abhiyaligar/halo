"""Gym train fault: hard_g330_resourcefield_canary_301."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_service
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE, SERVICE_CANARY

def inject_hard_g330_resourcefield_canary_301() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/env/-",
                "value": {
                    "name": "EPHEMERAL_REQ",
                    "valueFrom": {"resourceFieldRef": {"containerName": "web", "resource": "requests.ephemeral-storage", "divisor": "1"}},
                },
            }
        ]
    )
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "role": "canary-only"}}})
    patch_service(SERVICE_CANARY, {"spec": {"selector": {"app": "web-api", "role": "canary-only"}}})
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
    "id": "hard_g330_resourcefield_canary_301",
    "difficulty": "hard",
    "summary": 'unset resourceFieldRef, canary-only selectors, and HTTP 301',
    "inject": inject_hard_g330_resourcefield_canary_301,
    "set": "gym",
}
