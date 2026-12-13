"""Gym train fault: hard_g318_env_keys_acl_gates."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g318_env_keys_acl_gates() -> None:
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
    "id": "hard_g318_env_keys_acl_gates",
    "difficulty": "hard",
    "summary": 'missing ConfigMap keys, loopback ACL, and readiness gate',
    "inject": inject_hard_g318_env_keys_acl_gates,
    "set": "gym",
}
