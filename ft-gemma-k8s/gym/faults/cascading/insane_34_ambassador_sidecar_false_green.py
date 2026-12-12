"""Cascading fault: insane_34_ambassador_sidecar_false_green."""
from __future__ import annotations

from faults.utils.constants import CONFIGMAP_NGINX, IMAGE, NAMESPACE
from faults.utils.k8s import apply_yaml, patch_deployment


def inject_insane_34_ambassador_sidecar_false_green() -> None:
    # False-green pod: web /healthz returns 200 so pod is 2/2 Ready, while / proxies
    # to 127.0.0.1:9000. Sidecar listens on 9090 AND returns 503 on / (mounted via subPath).
    apply_yaml(
        f"""
apiVersion: v1
kind: ConfigMap
metadata:
  name: sidecar-nginx-config
  namespace: {NAMESPACE}
data:
  nginx.conf: |
    events {{}}
    http {{
      server {{
        listen 127.0.0.1:9090;
        location / {{
          add_header Content-Type text/plain;
          return 503 'backend-maintenance';
        }}
        location /healthz {{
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
                    "metadata": {"annotations": {"halo.fault/cascade": "insane-34"}},
                    "spec": {
                        "containers": [
                            {"name": "web"},
                            {
                                "name": "sidecar",
                                "image": IMAGE,
                                "command": ["nginx", "-c", "/etc/nginx/sidecar/nginx.conf", "-g", "daemon off;"],
                                "volumeMounts": [
                                    {
                                        "name": "sidecar-conf",
                                        "mountPath": "/etc/nginx/sidecar/nginx.conf",
                                        "subPath": "nginx.conf",
                                        "readOnly": True,
                                    }
                                ],
                            },
                        ],
                        "volumes": [
                            {"name": "sidecar-conf", "configMap": {"name": "sidecar-nginx-config"}},
                        ],
                    },
                }
            }
        }
    )


SCENARIO = {
    "id": "insane_34_ambassador_sidecar_false_green",
    "difficulty": "insane",
    "summary": "Pod 2/2 Ready false-green; web proxies to 9000 while subPath sidecar serves 503 on 9090",
    "inject": inject_insane_34_ambassador_sidecar_false_green,
    "set": "cascading",
}
