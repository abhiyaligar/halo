"""Gym train fault: mid_g191_invalid_conf_and_sa_deleted."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE_ACCOUNT

def inject_mid_g191_invalid_conf_and_sa_deleted() -> None:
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
    kubectl("delete", "serviceaccount", SERVICE_ACCOUNT, "-n", NAMESPACE, "--wait=true")
    patch_deployment({
        "spec": {"template": {"spec": {
            "automountServiceAccountToken": True,
            "containers": [{"name": "web"}],
        }}}
    })

SCENARIO = {
    "id": "mid_g191_invalid_conf_and_sa_deleted",
    "difficulty": "mid",
    "summary": 'nginx config is garbage and the ServiceAccount is deleted',
    "inject": inject_mid_g191_invalid_conf_and_sa_deleted,
    "set": "gym",
}
