"""Gym train fault: mid_g175_nginx_only_exact_healthz."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g175_nginx_only_exact_healthz() -> None:
    conf = """
server {
  listen 80;
  location = /healthz { return 200 'ok'; }
}
"""
    wrapped = "\n".join(f"    {ln}" if ln else "" for ln in conf.strip().splitlines())
    apply_yaml(f"""
apiVersion: v1
kind: ConfigMap
metadata:
  name: {CONFIGMAP_NGINX}
  namespace: {NAMESPACE}
data:
  default.conf: |
{wrapped}
""")
    patch_deployment({
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "exact-healthz-only"}}}}
    })

SCENARIO = {
    "id": "mid_g175_nginx_only_exact_healthz",
    "difficulty": "mid",
    "summary": 'only location = /healthz exists, so / has no handler and is not 200',
    "inject": inject_mid_g175_nginx_only_exact_healthz,
    "set": "gym",
}
