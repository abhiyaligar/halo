"""Gym train fault: hard_g357_resourcefield_auth_external."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE

def inject_hard_g357_resourcefield_auth_external() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/env/-",
                "value": {
                    "name": "EPHEMERAL_REQ",
                    "valueFrom": {"resourceFieldRef": {"containerName": "web", "resource": "requests.ephemeral-storage", "divisor": "1"}},
                },
            }
        ]
    )
    conf = """
server {
  listen 80;
  location /healthz { return 200 'ok'; }
  location / {
    auth_basic "halo";
    auth_basic_user_file /etc/nginx/missing.htpasswd;
  }
}
"""
    data_lines = ["    " + ln for ln in conf.strip().splitlines()]
    manifest_lines = [
        "apiVersion: v1",
        "kind: ConfigMap",
        "metadata:",
        f"  name: {CONFIGMAP_NGINX}",
        f"  namespace: {NAMESPACE}",
        "data:",
        "  default.conf: |",
        *data_lines,
    ]
    apply_yaml("\n".join(manifest_lines))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "auth-basic"}}}}})
    kubectl("delete", "svc", SERVICE, "-n", NAMESPACE, "--wait=true")
    apply_yaml(f"""
apiVersion: v1
kind: Service
metadata:
  name: {SERVICE}
  namespace: {NAMESPACE}
spec:
  type: ExternalName
  externalName: blackhole.invalid
""")

SCENARIO = {
    "id": "hard_g357_resourcefield_auth_external",
    "difficulty": "hard",
    "summary": 'unset resourceFieldRef, auth_basic, and ExternalName',
    "inject": inject_hard_g357_resourcefield_auth_external,
    "set": "gym",
}
