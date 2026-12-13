"""Gym train fault: hard_g379_startup_grpc_pvc_301."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g379_startup_grpc_pvc_301() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/startupProbe",
                "value": {"grpc": {"port": 80, "service": "startup.Missing"}, "failureThreshold": 3, "periodSeconds": 2},
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "data", "persistentVolumeClaim": {"claimName": "web-data-missing", "readOnly": False}},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/volumeMounts/-",
                "value": {"name": "data", "mountPath": "/data"},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/initContainers/0/volumeMounts/-",
                "value": {"name": "data", "mountPath": "/data"},
            }
        ]
    )
    head = "server {\n  listen 80;\n"
    body = "  location /healthz { return 200 'ok'; }\n  location / { return 301 /healthz; }\n"
    tail = "}\n"
    conf = head + body + tail
    apply_yaml(f"""
apiVersion: v1
kind: ConfigMap
metadata:
  name: {CONFIGMAP_NGINX}
  namespace: {NAMESPACE}
data:
  default.conf: |
{chr(10).join("    " + ln if ln else "" for ln in conf.splitlines())}
""")
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/nginx": "return-301"}},
    ])

SCENARIO = {
    "id": "hard_g379_startup_grpc_pvc_301",
    "difficulty": "hard",
    "summary": 'startup gRPC, missing PVC, and HTTP 301',
    "inject": inject_hard_g379_startup_grpc_pvc_301,
    "set": "gym",
}
