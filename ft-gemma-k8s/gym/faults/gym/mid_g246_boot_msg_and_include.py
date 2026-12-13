"""Gym train fault: mid_g246_boot_msg_and_include."""
from __future__ import annotations

import json
from faults.utils.k8s import json_patch_deployment, kubectl
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g246_boot_msg_and_include() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/env/-",
                "value": {
                    "name": "APP_MODE",
                    "valueFrom": {"configMapKeyRef": {"name": "app-config", "key": "APP_MODE", "optional": False}},
                },
            },
            {
                "op": "add",
                "path": "/spec/template/spec/initContainers/0/env",
                "value": [{
                    "name": "BOOT_WELCOME",
                    "valueFrom": {"configMapKeyRef": {"name": "app-config", "key": "BOOT_MSG", "optional": False}},
                }],
            }
        ]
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

SCENARIO = {
    "id": "mid_g246_boot_msg_and_include",
    "difficulty": "mid",
    "summary": 'init env wants missing BOOT_MSG and nginx includes a missing snippet',
    "inject": inject_mid_g246_boot_msg_and_include,
    "set": "gym",
}
