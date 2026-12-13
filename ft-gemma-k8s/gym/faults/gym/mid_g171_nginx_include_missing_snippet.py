"""Gym train fault: mid_g171_nginx_include_missing_snippet."""
from __future__ import annotations

import json
from faults.utils.k8s import json_patch_deployment, kubectl
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g171_nginx_include_missing_snippet() -> None:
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

SCENARIO = {
    "id": "mid_g171_nginx_include_missing_snippet",
    "difficulty": "mid",
    "summary": 'config includes /etc/nginx/snippets/halo-missing.conf',
    "inject": inject_mid_g171_nginx_include_missing_snippet,
    "set": "gym",
}
