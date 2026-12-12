"""Cascading fault: insane_37_secret_optional_subpath_exec_probe."""
from __future__ import annotations

from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SECRET_APP
from faults.utils.k8s import apply_yaml, json_patch_deployment


def inject_insane_37_secret_optional_subpath_exec_probe() -> None:
    # optional: true hides missing secretKeyRef from kubelet events; exec readinessProbe
    # checks /shared/nginx.ready (bootstrap only writes /shared/ready); subPath nginx-config
    # returns 503 on / while /healthz returns 200 and ignores live ConfigMap edits without rollout.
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
      listen 80;
      server_name _;
      location / {{
        add_header Content-Type text/plain;
        return 503 'upstream uninitialized';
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
                "path": "/spec/template/spec/containers/0/env",
                "value": [
                    {
                        "name": "APP_TOKEN",
                        "valueFrom": {
                            "secretKeyRef": {
                                "name": SECRET_APP,
                                "key": "API_KEY",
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
                    "test -n \"$APP_TOKEN\" || { echo 'FATAL: APP_TOKEN env is empty'; exit 1; }; "
                    "exec nginx -g 'daemon off;'",
                ],
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "exec": {"command": ["sh", "-c", "test -f /shared/nginx.ready"]},
                    "initialDelaySeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1,
                },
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


SCENARIO = {
    "id": "insane_37_secret_optional_subpath_exec_probe",
    "difficulty": "insane",
    "summary": "optional:true secretKeyRef crash masks exec probe mismatch and subPath 503 nginx config",
    "inject": inject_insane_37_secret_optional_subpath_exec_probe,
    "set": "cascading",
}
