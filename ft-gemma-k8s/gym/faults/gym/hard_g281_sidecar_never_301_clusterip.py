"""Gym train fault: hard_g281_sidecar_never_301_clusterip."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE

def inject_hard_g281_sidecar_never_301_clusterip() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "sidecar",
                    "image": "busybox:sidecar-never-local",
                    "imagePullPolicy": "Never",
                    "command": ["true"]
                }]
            }}}
        }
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
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([
            {"op": "replace", "path": "/spec/type", "value": "ClusterIP"},
            {"op": "replace", "path": "/spec/ports", "value": [{"name": "http", "port": 80, "targetPort": "http"}]},
        ]),
    )

SCENARIO = {
    "id": "hard_g281_sidecar_never_301_clusterip",
    "difficulty": "hard",
    "summary": 'sidecar Never-pull, HTTP 301, and ClusterIP Service',
    "inject": inject_hard_g281_sidecar_never_301_clusterip,
    "set": "gym",
}
