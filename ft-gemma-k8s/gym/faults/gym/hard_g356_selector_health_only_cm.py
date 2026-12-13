"""Gym train fault: hard_g356_selector_health_only_cm."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE

def inject_hard_g356_selector_health_only_cm() -> None:
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([{"op": "remove", "path": "/spec/selector"}]),
    )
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
    kubectl("delete", "configmap", CONFIGMAP_NGINX, "-n", NAMESPACE, "--wait=true")
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/cm-gone": "nginx"}}}}})

SCENARIO = {
    "id": "hard_g356_selector_health_only_cm",
    "difficulty": "hard",
    "summary": 'selector removed, only exact /healthz, and nginx-config deleted',
    "inject": inject_hard_g356_selector_health_only_cm,
    "set": "gym",
}
