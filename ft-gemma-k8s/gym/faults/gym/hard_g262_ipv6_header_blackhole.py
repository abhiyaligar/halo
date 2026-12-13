"""Gym train fault: hard_g262_ipv6_header_blackhole."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE
from faults.utils.nginx import replace_nginx_conf

def inject_hard_g262_ipv6_header_blackhole() -> None:
    replace_nginx_conf(listen=80, health_path="/healthz", restart=False)
    conf = """
server {
  listen [::]:80 ipv6only=on;
  location / { return 200 'ok'; }
  location /healthz { return 200 'ok'; }
}
"""
    kubectl(
        "patch", "cm", CONFIGMAP_NGINX, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([{"op": "replace", "path": "/data/default.conf", "value": conf}]),
    )
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "ipv6-only"}}}}})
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
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "json",
        "-p", json.dumps([{"op": "remove", "path": "/spec/selector"}]),
    )
    apply_yaml(f"""
apiVersion: v1
kind: Endpoints
metadata:
  name: {SERVICE}
  namespace: {NAMESPACE}
subsets:
  - addresses:
      - ip: 203.0.113.10
    ports:
      - name: http
        port: 80
        protocol: TCP
""")

SCENARIO = {
    "id": "hard_g262_ipv6_header_blackhole",
    "difficulty": "hard",
    "summary": 'nginx is IPv6-only, /healthz requires a header, and Endpoints are a blackhole',
    "inject": inject_hard_g262_ipv6_header_blackhole,
    "set": "gym",
}
