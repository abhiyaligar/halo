"""Gym train fault: mid_g196_auth_basic_and_app_config_gone."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_APP, CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g196_auth_basic_and_app_config_gone() -> None:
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
    kubectl("delete", "configmap", CONFIGMAP_APP, "-n", NAMESPACE, "--wait=false", "--ignore-not-found=true")
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/cm-gone": "app-config"}},
    ])

SCENARIO = {
    "id": "mid_g196_auth_basic_and_app_config_gone",
    "difficulty": "mid",
    "summary": 'auth_basic references a missing file and app-config is deleted',
    "inject": inject_mid_g196_auth_basic_and_app_config_gone,
    "set": "gym",
}
