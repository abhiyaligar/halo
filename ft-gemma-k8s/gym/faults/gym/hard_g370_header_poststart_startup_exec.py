"""Gym train fault: hard_g370_header_poststart_startup_exec."""
from __future__ import annotations

import json
from faults.utils.k8s import json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g370_header_poststart_startup_exec() -> None:
    conf = """
server {
  listen 80;
  location /healthz {
    if ($http_x_halo_probe != "1") { return 500; }
    return 200 'ok';
  }
  location / { return 200 'ok'; }
}
"""
    kubectl(
        "patch", "cm", CONFIGMAP_NGINX, "-n", NAMESPACE, "--type", "merge",
        "-p", json.dumps({"data": {"default.conf": conf}}),
        "--field-manager", "halo-fault",
    )
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "require-header"}}}}})
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "lifecycle": {"postStart": {"exec": {"command": ["sh", "-c", "exit 1"]}}}
                }]
            }}}
        }
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/startupProbe",
                "value": {
                    "exec": {"command": ["test", "-f", "/tmp/halo-booted"]},
                    "failureThreshold": 4,
                    "periodSeconds": 1,
                    "timeoutSeconds": 1,
                    "initialDelaySeconds": 0,
                },
            }
        ]
    )

SCENARIO = {
    "id": "hard_g370_header_poststart_startup_exec",
    "difficulty": "hard",
    "summary": 'probe header required, postStart exits, and startup file is missing',
    "inject": inject_hard_g370_header_poststart_startup_exec,
    "set": "gym",
}
