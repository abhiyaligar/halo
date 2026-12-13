"""Gym train fault: hard_g336_decoy_header_acl_external."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, DEPLOYMENT, NAMESPACE, SERVICE

def inject_hard_g336_decoy_header_acl_external() -> None:
    apply_yaml(f"""
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: decoy-deny-ingress
  namespace: {NAMESPACE}
spec:
  podSelector:
    matchLabels:
      app: {DEPLOYMENT}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress:
    - ports:
        - protocol: UDP
          port: 53
""")
    conf = """
server {
  listen 80;
  location /healthz {
    if ($http_x_halo_probe != "1") { return 500; }
    return 200 'ok';
  }
  location / { return 200 'ok'; }
}
"""
    kubectl(
        "patch", "cm", CONFIGMAP_NGINX, "-n", NAMESPACE, "--type", "merge",
        "-p", json.dumps({"data": {"default.conf": conf}}),
        "--field-manager", "halo-fault",
    )
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "require-header"}}}}})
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
    "id": "hard_g336_decoy_header_acl_external",
    "difficulty": "hard",
    "summary": 'NetworkPolicy decoy, required probe header, loopback ACL, and ExternalName',
    "inject": inject_hard_g336_decoy_header_acl_external,
    "set": "gym",
}
