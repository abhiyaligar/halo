"""Gym train fault: hard_g298_welcome_conf_invalid_cm_delete."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g298_welcome_conf_invalid_cm_delete() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/volumes/0",
                "value": {
                    "name": "nginx-conf",
                    "configMap": {
                        "name": "app-config",
                        "items": [{"key": "WELCOME", "path": "default.conf"}],
                    },
                },
            }
        ]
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
    kubectl("delete", "configmap", CONFIGMAP_NGINX, "-n", NAMESPACE, "--wait=true")
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/cm-gone": "nginx"}}}}})

SCENARIO = {
    "id": "hard_g298_welcome_conf_invalid_cm_delete",
    "difficulty": "hard",
    "summary": 'WELCOME mounted as conf, syntax then overwritten invalid, and the ConfigMap deleted',
    "inject": inject_hard_g298_welcome_conf_invalid_cm_delete,
    "set": "gym",
}
