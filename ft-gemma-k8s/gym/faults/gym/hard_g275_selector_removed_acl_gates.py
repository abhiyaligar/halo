"""Gym train fault: hard_g275_selector_removed_acl_gates."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE

def inject_hard_g275_selector_removed_acl_gates() -> None:
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([{"op": "remove", "path": "/spec/selector"}]),
    )
    conf = """
server {
  listen 80;
  location /healthz { allow 127.0.0.1; deny all; return 200 'ok'; }
  location / { allow 127.0.0.1; deny all; return 200 'ok'; }
}
"""
    indented = []
    indented.extend("    " + line if line else "" for line in conf.strip().splitlines())
    apply_yaml(
        f"apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: {CONFIGMAP_NGINX}\n  namespace: {NAMESPACE}\ndata:\n  default.conf: |\n"
        + "\n".join(indented)
    )
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "acl-loopback"}}}}})
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/readinessGates",
                "value": [{"conditionType": "halo.dev/dependencies-ready"}],
            }
        ]
    )

SCENARIO = {
    "id": "hard_g275_selector_removed_acl_gates",
    "difficulty": "hard",
    "summary": 'selector is removed, nginx denies non-loopback, and a readiness gate is required',
    "inject": inject_hard_g275_selector_removed_acl_gates,
    "set": "gym",
}
