"""Cascading fault: insane_40_full_stack_release_cascade."""
from __future__ import annotations

from faults.utils.constants import CONFIGMAP_NGINX, IMAGE, NAMESPACE, NODE_PORT, SECRET_APP, SERVICE
from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment, patch_service


def inject_insane_40_full_stack_release_cascade() -> None:
    # 5-layer release v2 failure:
    # 1. ResourceQuota cpu 60m blocks pod creation after Recreate (needs 70m).
    # 2. bootstrap initContainer fails on missing v2 lock.
    # 3. web crashes on empty optional:true APP_TOKEN AND readOnlyRootFilesystem nginx pid/cache.
    # 4. web-api-svc targets 8080 instead of 80.
    # 5. subPath nginx-config proxies / to 127.0.0.1:9000 while sidecar listens on 9090 (502 false-green).
    apply_yaml(
        f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    pods: "2"
    requests.cpu: "60m"
    requests.memory: 160Mi
    limits.cpu: "400m"
    limits.memory: 256Mi
    persistentvolumeclaims: "4"
    services: "6"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: sidecar-v2-config
  namespace: {NAMESPACE}
data:
  nginx.conf: |
    events {{}}
    http {{
      server {{
        listen 127.0.0.1:9090;
        location / {{
          add_header Content-Type text/plain;
          return 200 'ok';
        }}
      }}
    }}
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: {CONFIGMAP_NGINX}
  namespace: {NAMESPACE}
data:
  default.conf: |
    server {{
      listen 80;
      server_name _;
      location /healthz {{
        add_header Content-Type text/plain;
        return 200 'ok';
      }}
      location / {{
        proxy_pass http://127.0.0.1:9000;
        proxy_connect_timeout 1s;
        proxy_read_timeout 3s;
      }}
    }}
"""
    )
    patch_deployment(
        {
            "spec": {
                "template": {
                    "metadata": {"annotations": {"halo.fault/cascade": "insane-40"}},
                    "spec": {
                        "initContainers": [
                            {
                                "name": "bootstrap",
                                "image": IMAGE,
                                "command": ["sh", "-c", "echo 'FATAL: release v2 lock missing' >&2; exit 1"],
                            }
                        ],
                        "containers": [
                            {
                                "name": "web",
                                "securityContext": {"readOnlyRootFilesystem": True},
                            },
                            {
                                "name": "sidecar",
                                "image": IMAGE,
                                "command": ["nginx", "-c", "/etc/nginx/sidecar/nginx.conf", "-g", "daemon off;"],
                                "volumeMounts": [
                                    {"name": "sidecar-conf", "mountPath": "/etc/nginx/sidecar", "readOnly": True},
                                ],
                            },
                        ],
                        "volumes": [
                            {"name": "sidecar-conf", "configMap": {"name": "sidecar-v2-config"}},
                        ],
                    },
                }
            }
        },
        recreate=False,
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/env",
                "value": [
                    {
                        "name": "APP_TOKEN",
                        "valueFrom": {
                            "secretKeyRef": {
                                "name": SECRET_APP,
                                "key": "V2_TOKEN",
                                "optional": True,
                            }
                        },
                    }
                ],
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/command",
                "value": [
                    "/bin/sh",
                    "-c",
                    "test -n \"$APP_TOKEN\" || { echo 'FATAL: APP_TOKEN empty'; exit 1; }; "
                    "exec nginx -g 'daemon off;'",
                ],
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/volumeMounts",
                "value": [
                    {
                        "name": "nginx-conf",
                        "mountPath": "/etc/nginx/conf.d/default.conf",
                        "subPath": "default.conf",
                        "readOnly": True,
                    },
                    {"name": "shared", "mountPath": "/shared"},
                    {"name": "token", "mountPath": "/var/run/secrets/app", "readOnly": True},
                ],
            },
        ]
    )
    patch_service(
        SERVICE,
        {"spec": {"ports": [{"name": "http", "port": 80, "targetPort": 8080, "nodePort": NODE_PORT}]}},
    )


SCENARIO = {
    "id": "insane_40_full_stack_release_cascade",
    "difficulty": "insane",
    "summary": "5-layer cascade: Quota cpu deadlock -> init fail -> optional secret + ro rootfs -> Service 8080 -> subPath 9000/9090 proxy 502",
    "inject": inject_insane_40_full_stack_release_cascade,
    "set": "cascading",
}
