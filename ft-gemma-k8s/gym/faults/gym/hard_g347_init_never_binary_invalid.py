"""Gym train fault: hard_g347_init_never_binary_invalid."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g347_init_never_binary_invalid() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "initContainers": [{
                    "name": "bootstrap",
                    "image": "nginx:init-never-local",
                    "imagePullPolicy": "Never",
                    "command": ["true"]
                }]
            }}}
        }
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/volumeMounts/0",
                "value": {
                    "name": "nginx-conf",
                    "mountPath": "/usr/sbin/nginx",
                    "subPath": "default.conf",
                    "readOnly": True,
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

SCENARIO = {
    "id": "hard_g347_init_never_binary_invalid",
    "difficulty": "hard",
    "summary": 'init Never-pull, nginx binary masked, and invalid config text',
    "inject": inject_hard_g347_init_never_binary_invalid,
    "set": "gym",
}
