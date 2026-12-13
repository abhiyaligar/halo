"""Gym train fault: hard_g339_quit_args_include_deleted_svc."""
from __future__ import annotations

import json
from faults.utils.k8s import json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE

def inject_hard_g339_quit_args_include_deleted_svc() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "args": ["-s", "quit"],
                    "workingDir": "/etc/nginx"
                }]
            }}}
        }
    )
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
    kubectl("delete", "svc", SERVICE, "-n", NAMESPACE, "--wait=true", "--ignore-not-found=true")

SCENARIO = {
    "id": "hard_g339_quit_args_include_deleted_svc",
    "difficulty": "hard",
    "summary": 'nginx -s quit, missing include, and the Service deleted',
    "inject": inject_hard_g339_quit_args_include_deleted_svc,
    "set": "gym",
}
