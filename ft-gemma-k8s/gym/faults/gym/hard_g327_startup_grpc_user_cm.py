"""Gym train fault: hard_g327_startup_grpc_user_cm."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g327_startup_grpc_user_cm() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/startupProbe",
                "value": {"grpc": {"port": 80, "service": "startup.Missing"}, "failureThreshold": 3, "periodSeconds": 2},
            }
        ]
    )
    conf = """
server {
  listen 80;
  user nobody;
  location / { return 200 'ok'; }
  location /healthz { return 200 'ok'; }
}
"""
    blob = conf.replace("nobody", "nobody")
    apply_yaml("apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: %s\n  namespace: %s\ndata:\n  default.conf: |\n%s\n" % (
        CONFIGMAP_NGINX,
        NAMESPACE,
        "\n".join("    " + ln for ln in blob.splitlines()),
    ))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "user-directive"}}}}})
    kubectl("delete", "configmap", CONFIGMAP_NGINX, "-n", NAMESPACE, "--wait=true")
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/cm-gone": "nginx"}}}}})

SCENARIO = {
    "id": "hard_g327_startup_grpc_user_cm",
    "difficulty": "hard",
    "summary": 'startup gRPC, illegal user directive, and nginx-config deleted',
    "inject": inject_hard_g327_startup_grpc_user_cm,
    "set": "gym",
}
