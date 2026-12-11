"""Gym train fault: hard_g80_cm_binary_corrupt_nginx."""
from __future__ import annotations
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE
from faults.utils.k8s import apply_yaml, patch_deployment
import time

def inject_hard_g80_cm_binary_corrupt_nginx() -> None:
    apply_yaml(f"""
apiVersion: v1
kind: ConfigMap
metadata:
  name: {CONFIGMAP_NGINX}
  namespace: {NAMESPACE}
data:
  default.conf: |
    this is not valid nginx {{{{
""")
    patch_deployment({
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "corrupt"}},
                 "spec": {"containers": [{"name": "web"}]}}}
    })
    time.sleep(2)

SCENARIO = {
    "id": "hard_g80_cm_binary_corrupt_nginx",
    "difficulty": "hard",
    "summary": 'nginx ConfigMap default.conf is invalid syntax',
    "inject": inject_hard_g80_cm_binary_corrupt_nginx,
    "set": "gym"
}
