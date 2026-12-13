"""Gym train fault: hard_g381_blackhole_cache_invalid."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE

def inject_hard_g381_blackhole_cache_invalid() -> None:
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([{"op": "remove", "path": "/spec/selector"}]),
    )
    apply_yaml(f"""
apiVersion: v1
kind: Endpoints
metadata:
  name: {SERVICE}
  namespace: {NAMESPACE}
subsets:
  - addresses:
      - ip: 203.0.113.10
    ports:
      - name: http
        port: 80
        protocol: TCP
""")
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "nginx-cache", "emptyDir": {"medium": "Memory", "sizeLimit": "1Ki"}},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/volumeMounts/-",
                "value": {"name": "nginx-cache", "mountPath": "/var/cache/nginx"},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "nginx-run", "emptyDir": {"sizeLimit": "1Ki"}},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/volumeMounts/-",
                "value": {"name": "nginx-run", "mountPath": "/var/run"},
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
    "id": "hard_g381_blackhole_cache_invalid",
    "difficulty": "hard",
    "summary": 'blackhole Endpoints, 1Ki cache, and invalid nginx conf',
    "inject": inject_hard_g381_blackhole_cache_invalid,
    "set": "gym",
}
