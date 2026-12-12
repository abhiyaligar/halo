"""Cascading fault: insane_39_init_sidecar_upstream_chain."""
from __future__ import annotations

from faults.utils.constants import CONFIGMAP_NGINX, IMAGE, NAMESPACE, NODE_PORT, SERVICE
from faults.utils.k8s import apply_yaml, patch_deployment, patch_service


def inject_insane_39_init_sidecar_upstream_chain() -> None:
    # 3-container coupled failure:
    # 1. bootstrap exits 0 (looks healthy!) while writing wrong upstream port 9001
    #    to /shared/upstream.conf and omitting /shared/backend.ok.
    # 2. sidecar crash-loops waiting for /shared/backend.ok (listens on 9000).
    # 3. web includes /shared/upstream.conf and proxies / to app_backend (502 until
    #    init output + Pod rollout match sidecar:9000), while Service also targets 8080.
    apply_yaml(
        f"""
apiVersion: v1
kind: ConfigMap
metadata:
  name: sidecar-upstream-config
  namespace: {NAMESPACE}
data:
  nginx.conf: |
    events {{}}
    http {{
      server {{
        listen 127.0.0.1:9000;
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
    include /shared/upstream.conf;
    server {{
      listen 80;
      server_name _;
      location /healthz {{
        add_header Content-Type text/plain;
        return 200 'ok';
      }}
      location / {{
        proxy_pass http://app_backend;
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
                    "metadata": {"annotations": {"halo.fault/cascade": "insane-39"}},
                    "spec": {
                        "initContainers": [
                            {
                                "name": "bootstrap",
                                "image": IMAGE,
                                "command": [
                                    "sh",
                                    "-c",
                                    "echo bootstrap-ok > /shared/ready && "
                                    "printf 'upstream app_backend { server 127.0.0.1:9001; }\\n' > /shared/upstream.conf",
                                ],
                            }
                        ],
                        "containers": [
                            {"name": "web"},
                            {
                                "name": "sidecar",
                                "image": IMAGE,
                                "command": [
                                    "/bin/sh",
                                    "-c",
                                    "test -f /shared/backend.ok || { echo 'missing /shared/backend.ok'; exit 1; }; "
                                    "exec nginx -c /etc/nginx/sidecar/nginx.conf -g 'daemon off;'",
                                ],
                                "volumeMounts": [
                                    {"name": "shared", "mountPath": "/shared"},
                                    {"name": "sidecar-conf", "mountPath": "/etc/nginx/sidecar", "readOnly": True},
                                ],
                            },
                        ],
                        "volumes": [
                            {"name": "sidecar-conf", "configMap": {"name": "sidecar-upstream-config"}},
                        ],
                    },
                }
            }
        }
    )
    patch_service(
        SERVICE,
        {"spec": {"ports": [{"name": "http", "port": 80, "targetPort": 8080, "nodePort": NODE_PORT}]}},
    )


SCENARIO = {
    "id": "insane_39_init_sidecar_upstream_chain",
    "difficulty": "insane",
    "summary": "Init exits 0 with poisoned upstream.conf:9001 and missing backend.ok, breaking sidecar, proxy, and Service",
    "inject": inject_insane_39_init_sidecar_upstream_chain,
    "set": "cascading",
}
