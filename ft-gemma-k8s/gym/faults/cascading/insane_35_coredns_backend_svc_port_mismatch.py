"""Cascading fault: insane_35_coredns_backend_svc_port_mismatch."""
from __future__ import annotations

from faults.utils.constants import CONFIGMAP_NGINX, DEPLOYMENT, IMAGE, NAMESPACE
from faults.utils.k8s import apply_yaml, patch_deployment


def inject_insane_35_coredns_backend_svc_port_mismatch() -> None:
    # web serves /healthz=200 (pod stays 2/2 Ready) and proxies / via CoreDNS to
    # web-backend-svc:80. Three breaks in the service chain: missing selector label
    # (no endpoints), Service port 8000!=80, and targetPort 8082!=sidecar 8081.
    apply_yaml(
        f"""
apiVersion: v1
kind: ConfigMap
metadata:
  name: backend-nginx-config
  namespace: {NAMESPACE}
data:
  nginx.conf: |
    events {{}}
    http {{
      server {{
        listen 8081;
        location / {{
          add_header Content-Type text/plain;
          return 200 'ok';
        }}
      }}
    }}
---
apiVersion: v1
kind: Service
metadata:
  name: web-backend-svc
  namespace: {NAMESPACE}
spec:
  type: ClusterIP
  selector:
    app: {DEPLOYMENT}
    component: backend
  ports:
    - name: backend
      port: 8000
      targetPort: 8082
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
        proxy_pass http://web-backend-svc.{NAMESPACE}.svc.cluster.local:80;
        proxy_connect_timeout 2s;
        proxy_read_timeout 4s;
      }}
    }}
"""
    )
    patch_deployment(
        {
            "spec": {
                "template": {
                    "metadata": {"annotations": {"halo.fault/cascade": "insane-35"}},
                    "spec": {
                        "containers": [
                            {"name": "web"},
                            {
                                "name": "sidecar",
                                "image": IMAGE,
                                "command": ["nginx", "-c", "/etc/nginx/sidecar/nginx.conf", "-g", "daemon off;"],
                                "ports": [{"name": "backend", "containerPort": 8081}],
                                "volumeMounts": [
                                    {
                                        "name": "backend-conf",
                                        "mountPath": "/etc/nginx/sidecar",
                                        "readOnly": True,
                                    }
                                ],
                            },
                        ],
                        "volumes": [
                            {"name": "backend-conf", "configMap": {"name": "backend-nginx-config"}},
                        ],
                    },
                }
            }
        }
    )


SCENARIO = {
    "id": "insane_35_coredns_backend_svc_port_mismatch",
    "difficulty": "insane",
    "summary": "Pod Ready while CoreDNS upstream web-backend-svc has empty endpoints, wrong port, and wrong targetPort",
    "inject": inject_insane_35_coredns_backend_svc_port_mismatch,
    "set": "cascading",
}
