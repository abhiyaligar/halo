"""Gym train fault: mid_g250_externalname_and_upstream."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE

def inject_mid_g250_externalname_and_upstream() -> None:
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

SCENARIO = {
    "id": "mid_g250_externalname_and_upstream",
    "difficulty": "mid",
    "summary": 'Service is ExternalName and / proxies to a dead upstream',
    "inject": inject_mid_g250_externalname_and_upstream,
    "set": "gym",
}
