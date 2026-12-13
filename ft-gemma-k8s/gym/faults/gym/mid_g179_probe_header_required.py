"""Gym train fault: mid_g179_probe_header_required."""
from __future__ import annotations

import json
from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g179_probe_header_required() -> None:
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

SCENARIO = {
    "id": "mid_g179_probe_header_required",
    "difficulty": "mid",
    "summary": 'nginx /healthz returns 500 unless X-Halo-Probe is 1, and the probe does not send it',
    "inject": inject_mid_g179_probe_header_required,
    "set": "gym",
}
