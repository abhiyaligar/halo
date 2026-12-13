"""Gym train fault: hard_g384_poststart_tcp_ipv6_udp."""
from __future__ import annotations

import json
from faults.utils.k8s import json_patch_deployment, kubectl, patch_deployment, patch_service
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, NODE_PORT, SERVICE
from faults.utils.nginx import replace_nginx_conf

def inject_hard_g384_poststart_tcp_ipv6_udp() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/lifecycle",
                "value": {"postStart": {"tcpSocket": {"port": 9}}},
            }
        ]
    )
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
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "http", "nodePort": NODE_PORT, "protocol": "UDP"
    }]}})

SCENARIO = {
    "id": "hard_g384_poststart_tcp_ipv6_udp",
    "difficulty": "hard",
    "summary": 'postStart TCP port 9, IPv6-only listen, and UDP Service',
    "inject": inject_hard_g384_poststart_tcp_ipv6_udp,
    "set": "gym",
}
