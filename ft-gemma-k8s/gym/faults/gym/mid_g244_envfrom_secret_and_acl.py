"""Gym train fault: mid_g244_envfrom_secret_and_acl."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g244_envfrom_secret_and_acl() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "envFrom": [
                        {"configMapRef": {"name": "app-config"}},
                        {"secretRef": {"name": "app-secret-v2", "optional": False}}
                    ]
                }]
            }}}
        }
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

SCENARIO = {
    "id": "mid_g244_envfrom_secret_and_acl",
    "difficulty": "mid",
    "summary": 'a second envFrom secret is missing and nginx denies non-loopback',
    "inject": inject_mid_g244_envfrom_secret_and_acl,
    "set": "gym",
}
