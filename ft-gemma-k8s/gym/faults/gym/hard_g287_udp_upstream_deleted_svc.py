"""Gym train fault: hard_g287_udp_upstream_deleted_svc."""
from __future__ import annotations

import json
from faults.utils.k8s import kubectl, patch_deployment, patch_service
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, NODE_PORT, SERVICE

def inject_hard_g287_udp_upstream_deleted_svc() -> None:
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "http", "nodePort": NODE_PORT, "protocol": "UDP"
    }]}})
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
    kubectl("delete", "svc", SERVICE, "-n", NAMESPACE, "--wait=true", "--ignore-not-found=true")

SCENARIO = {
    "id": "hard_g287_udp_upstream_deleted_svc",
    "difficulty": "hard",
    "summary": 'protocol is UDP, / proxies to a dead upstream, and the Service object is then deleted',
    "inject": inject_hard_g287_udp_upstream_deleted_svc,
    "set": "gym",
}
