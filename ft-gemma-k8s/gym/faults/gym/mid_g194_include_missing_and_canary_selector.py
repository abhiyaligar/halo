"""Gym train fault: mid_g194_include_missing_and_canary_selector."""
from __future__ import annotations

import json
from faults.utils.k8s import json_patch_deployment, kubectl, patch_service
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE, SERVICE_CANARY

def inject_mid_g194_include_missing_and_canary_selector() -> None:
    conf = """
server {
  listen 80;
  include /etc/nginx/snippets/halo-missing.conf;
  location /healthz { return 200 'ok'; }
}
"""
    patch = {"data": {"default.conf": conf, "unused.conf": "# pad"}}
    kubectl("patch", "cm", CONFIGMAP_NGINX, "-n", NAMESPACE, "--type", "merge", "-p", json.dumps(patch))
    json_patch_deployment([
        {"op": "replace", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/nginx": "include-missing"}},
    ])
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "role": "canary-only"}}})
    patch_service(SERVICE_CANARY, {"spec": {"selector": {"app": "web-api", "role": "canary-only"}}})

SCENARIO = {
    "id": "mid_g194_include_missing_and_canary_selector",
    "difficulty": "mid",
    "summary": 'nginx include path is missing and both Services select a role label pods lack',
    "inject": inject_mid_g194_include_missing_and_canary_selector,
    "set": "gym",
}
