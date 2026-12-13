"""Gym train fault: hard_g351_decoy_netpol_upstream_clusterip."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, DEPLOYMENT, NAMESPACE, SERVICE

def inject_hard_g351_decoy_netpol_upstream_clusterip() -> None:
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
upstream dead {
  server 127.0.0.1:9;
}
server {
  listen 80;
  location /healthz { return 200 'ok'; }
  location / { proxy_pass http://dead; }
}
"""
    kubectl(
        "patch", "cm", CONFIGMAP_NGINX, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([{"op": "replace", "path": "/data/default.conf", "value": conf}]),
    )
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "upstream-dead"}}}}})
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([
            {"op": "replace", "path": "/spec/type", "value": "ClusterIP"},
            {"op": "replace", "path": "/spec/ports", "value": [{"name": "http", "port": 80, "targetPort": "http"}]},
        ]),
    )

SCENARIO = {
    "id": "hard_g351_decoy_netpol_upstream_clusterip",
    "difficulty": "hard",
    "summary": 'deny NetworkPolicy is a decoy; / proxies nowhere and the Service is ClusterIP',
    "inject": inject_hard_g351_decoy_netpol_upstream_clusterip,
    "set": "gym",
}
