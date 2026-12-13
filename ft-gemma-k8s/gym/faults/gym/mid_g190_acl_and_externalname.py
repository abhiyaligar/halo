"""Gym train fault: mid_g190_acl_and_externalname."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE

def inject_mid_g190_acl_and_externalname() -> None:
    conf = """
server {
  listen 80;
  location /healthz { allow 127.0.0.1; deny all; return 200 'ok'; }
  location / { allow 127.0.0.1; deny all; return 200 'ok'; }
}
"""
    indented = []
    indented.extend("    " + line if line else "" for line in conf.strip().splitlines())
    apply_yaml(
        f"apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: {CONFIGMAP_NGINX}\n  namespace: {NAMESPACE}\ndata:\n  default.conf: |\n"
        + "\n".join(indented)
    )
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "acl-loopback"}}}}})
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
    "id": "mid_g190_acl_and_externalname",
    "difficulty": "mid",
    "summary": 'nginx denies non-loopback clients and the Service is replaced with ExternalName',
    "inject": inject_mid_g190_acl_and_externalname,
    "set": "gym",
}
