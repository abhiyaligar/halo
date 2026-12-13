"""Gym train fault: mid_g220_grpc_liveness_and_health_only."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g220_grpc_liveness_and_health_only() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/livenessProbe",
                "value": {
                    "grpc": {"port": 80, "service": "halo.missing.Health"},
                    "initialDelaySeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1,
                    "timeoutSeconds": 1,
                    "successThreshold": 1,
                },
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

SCENARIO = {
    "id": "mid_g220_grpc_liveness_and_health_only",
    "difficulty": "mid",
    "summary": 'liveness is gRPC and nginx only has an exact /healthz location',
    "inject": inject_mid_g220_grpc_liveness_and_health_only,
    "set": "gym",
}
