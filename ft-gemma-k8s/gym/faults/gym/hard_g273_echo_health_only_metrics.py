"""Gym train fault: hard_g273_echo_health_only_metrics."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment, patch_service
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, NODE_PORT, SERVICE

def inject_hard_g273_echo_health_only_metrics() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/command",
                "value": ["echo", "halo"],
            }
        ]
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
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/spec/containers/0/ports/-", "value": {"name": "metrics", "containerPort": 9090}},
    ])
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "metrics", "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "hard_g273_echo_health_only_metrics",
    "difficulty": "hard",
    "summary": 'echo command, only exact /healthz, and metrics targetPort',
    "inject": inject_hard_g273_echo_health_only_metrics,
    "set": "gym",
}
