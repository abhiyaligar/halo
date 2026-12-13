"""Gym train fault: hard_g278_deleted_svc_auth_include."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE

def inject_hard_g278_deleted_svc_auth_include() -> None:
    kubectl("delete", "svc", SERVICE, "-n", NAMESPACE, "--wait=true", "--ignore-not-found=true")
    conf = """
server {
  listen 80;
  location /healthz { return 200 'ok'; }
  location / {
    auth_basic "halo";
    auth_basic_user_file /etc/nginx/missing.htpasswd;
  }
}
"""
    data_lines = ["    " + ln for ln in conf.strip().splitlines()]
    manifest_lines = [
        "apiVersion: v1",
        "kind: ConfigMap",
        "metadata:",
        f"  name: {CONFIGMAP_NGINX}",
        f"  namespace: {NAMESPACE}",
        "data:",
        "  default.conf: |",
        *data_lines,
    ]
    apply_yaml("\n".join(manifest_lines))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "auth-basic"}}}}})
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
    "id": "hard_g278_deleted_svc_auth_include",
    "difficulty": "hard",
    "summary": 'Service deleted, auth_basic file missing, and include path missing',
    "inject": inject_hard_g278_deleted_svc_auth_include,
    "set": "gym",
}
