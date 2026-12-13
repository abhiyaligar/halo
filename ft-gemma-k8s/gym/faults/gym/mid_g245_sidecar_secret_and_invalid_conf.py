"""Gym train fault: mid_g245_sidecar_secret_and_invalid_conf."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g245_sidecar_secret_and_invalid_conf() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "sidecar",
                    "envFrom": [{"secretRef": {"name": "sidecar-secrets", "optional": False}}],
                    "env": [{"name": "SIDECAR_MODE", "value": "required"}]
                }]
            }}}
        }
    )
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
    "id": "mid_g245_sidecar_secret_and_invalid_conf",
    "difficulty": "mid",
    "summary": 'sidecar envFrom secret is missing and default.conf is not valid nginx',
    "inject": inject_mid_g245_sidecar_secret_and_invalid_conf,
    "set": "gym",
}
