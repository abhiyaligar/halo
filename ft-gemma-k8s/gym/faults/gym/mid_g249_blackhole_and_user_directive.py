"""Gym train fault: mid_g249_blackhole_and_user_directive."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE, SERVICE

def inject_mid_g249_blackhole_and_user_directive() -> None:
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
    conf = """
server {
  listen 80;
  user nobody;
  location / { return 200 'ok'; }
  location /healthz { return 200 'ok'; }
}
"""
    blob = conf.replace("nobody", "nobody")
    apply_yaml("apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: %s\n  namespace: %s\ndata:\n  default.conf: |\n%s\n" % (
        CONFIGMAP_NGINX,
        NAMESPACE,
        "\n".join("    " + ln for ln in blob.splitlines()),
    ))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "user-directive"}}}}})

SCENARIO = {
    "id": "mid_g249_blackhole_and_user_directive",
    "difficulty": "mid",
    "summary": 'Endpoints point at 203.0.113.10 and the server block contains a user directive',
    "inject": inject_mid_g249_blackhole_and_user_directive,
    "set": "gym",
}
