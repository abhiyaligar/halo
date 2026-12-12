"""Cascading fault: insane_38_volume_mount_shadow_port_name."""
from __future__ import annotations

from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE
from faults.utils.k8s import apply_yaml, json_patch_deployment


def inject_insane_38_volume_mount_shadow_port_name() -> None:
    # nginx-conf is mounted into a subdirectory (/etc/nginx/conf.d/custom), which
    # nginx.conf's `include /etc/nginx/conf.d/*.conf;` ignores — silently falling back
    # to the image's baked-in default.conf (port 80, no /healthz -> 404 probe loop).
    # Fixing the mount reveals listen 8080 + port name http-app vs Service targetPort http.
    apply_yaml(
        f"""
apiVersion: v1
kind: ConfigMap
metadata:
  name: {CONFIGMAP_NGINX}
  namespace: {NAMESPACE}
data:
  default.conf: |
    server {{
      listen 8080;
      server_name _;
      location / {{
        add_header Content-Type text/plain;
        return 200 'ok';
      }}
      location /healthz {{
        add_header Content-Type text/plain;
        return 200 'ok';
      }}
    }}
"""
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/ports",
                "value": [{"name": "http-app", "containerPort": 8080}],
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/volumeMounts",
                "value": [
                    {"name": "nginx-conf", "mountPath": "/etc/nginx/conf.d/custom", "readOnly": True},
                    {"name": "shared", "mountPath": "/shared"},
                    {"name": "token", "mountPath": "/var/run/secrets/app", "readOnly": True},
                ],
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "httpGet": {"path": "/healthz", "port": 8080},
                    "initialDelaySeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1,
                },
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/livenessProbe",
                "value": {
                    "httpGet": {"path": "/healthz", "port": 8080},
                    "initialDelaySeconds": 3,
                    "periodSeconds": 3,
                    "failureThreshold": 2,
                },
            },
        ]
    )


SCENARIO = {
    "id": "insane_38_volume_mount_shadow_port_name",
    "difficulty": "insane",
    "summary": "Subdirectory mountPath hides nginx-config (404 /healthz), masking port 8080 and renamed targetPort http-app",
    "inject": inject_insane_38_volume_mount_shadow_port_name,
    "set": "cascading",
}
