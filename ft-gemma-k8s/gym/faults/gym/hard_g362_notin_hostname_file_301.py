"""Gym train fault: hard_g362_notin_hostname_file_301."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g362_notin_hostname_file_301() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "affinity": {"nodeAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": {
                    "nodeSelectorTerms": [{
                        "matchExpressions": [{
                            "key": "kubernetes.io/os",
                            "operator": "NotIn",
                            "values": ["linux"]
                        }],
                        "matchFields": [{
                            "key": "metadata.name",
                            "operator": "NotIn",
                            "values": ["kubelet-placeholder"]
                        }]
                    }]
                }}},
                "containers": [{"name": "web"}]
            }}}
        }
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "hostname-file", "hostPath": {"path": "/etc/hostname", "type": "File"}},
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/volumeMounts/0",
                "value": {"name": "hostname-file", "mountPath": "/etc/nginx/conf.d/default.conf", "subPath": "hostname"},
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
    "id": "hard_g362_notin_hostname_file_301",
    "difficulty": "hard",
    "summary": 'NotIn linux affinity, hostname over conf, and HTTP 301',
    "inject": inject_hard_g362_notin_hostname_file_301,
    "set": "gym",
}
