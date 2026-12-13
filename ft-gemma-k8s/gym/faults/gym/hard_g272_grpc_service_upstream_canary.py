"""Gym train fault: hard_g272_grpc_service_upstream_canary."""
from __future__ import annotations

import json
from faults.utils.k8s import json_patch_deployment, kubectl, patch_deployment, patch_service
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE, SERVICE_CANARY

def inject_hard_g272_grpc_service_upstream_canary() -> None:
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
upstream dead {
  server 127.0.0.1:9;
}
server {
  listen 80;
  location /healthz { return 200 'ok'; }
  location / { proxy_pass http://dead; }
}
"""
    kubectl(
        "patch", "cm", CONFIGMAP_NGINX, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([{"op": "replace", "path": "/data/default.conf", "value": conf}]),
    )
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "upstream-dead"}}}}})
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "role": "canary-only"}}})
    patch_service(SERVICE_CANARY, {"spec": {"selector": {"app": "web-api", "role": "canary-only"}}})

SCENARIO = {
    "id": "hard_g272_grpc_service_upstream_canary",
    "difficulty": "hard",
    "summary": 'liveness gRPC names a missing service, / proxies nowhere, and selectors want canary role',
    "inject": inject_hard_g272_grpc_service_upstream_canary,
    "set": "gym",
}
