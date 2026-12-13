"""Gym train fault: hard_g319_poststart_http_cache_blackhole."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SERVICE

def inject_hard_g319_poststart_http_cache_blackhole() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "lifecycle": {
                        "postStart": {"httpGet": {"path": "/healthz", "port": 9, "scheme": "HTTP"}},
                        "preStop": {"exec": {"command": ["true"]}}
                    }
                }]
            }}}
        }
    )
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

SCENARIO = {
    "id": "hard_g319_poststart_http_cache_blackhole",
    "difficulty": "hard",
    "summary": 'postStart HTTP hook, 1Ki cache, and blackhole Endpoints',
    "inject": inject_hard_g319_poststart_http_cache_blackhole,
    "set": "gym",
}
