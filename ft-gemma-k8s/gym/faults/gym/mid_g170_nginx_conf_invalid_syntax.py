"""Gym train fault: mid_g170_nginx_conf_invalid_syntax."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g170_nginx_conf_invalid_syntax() -> None:
    conf = "this is not nginx { listen 80; !!!\n"
    apply_yaml(f"""
apiVersion: v1
kind: ConfigMap
metadata:
  name: {CONFIGMAP_NGINX}
  namespace: {NAMESPACE}
  annotations:
    halo.fault/nginx: invalid-syntax
data:
  default.conf: |
    {conf}
""")
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "invalid"}}}}})

SCENARIO = {
    "id": "mid_g170_nginx_conf_invalid_syntax",
    "difficulty": "mid",
    "summary": 'default.conf is replaced with text nginx cannot parse',
    "inject": inject_mid_g170_nginx_conf_invalid_syntax,
    "set": "gym",
}
