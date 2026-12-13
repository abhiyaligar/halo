"""Gym train fault: hard_g293_user_ipv6_health_only."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE
from faults.utils.nginx import replace_nginx_conf

def inject_hard_g293_user_ipv6_health_only() -> None:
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
  location = /healthz { return 200 'ok'; }
}
"""
    wrapped = "\n".join(f"    {ln}" if ln else "" for ln in conf.strip().splitlines())
    apply_yaml(f"""
apiVersion: v1
kind: ConfigMap
metadata:
  name: {CONFIGMAP_NGINX}
  namespace: {NAMESPACE}
data:
  default.conf: |
{wrapped}
""")
    patch_deployment({
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "exact-healthz-only"}}}}
    })

SCENARIO = {
    "id": "hard_g293_user_ipv6_health_only",
    "difficulty": "hard",
    "summary": 'illegal user directive, IPv6-only listen, and a config that only serves exact /healthz',
    "inject": inject_hard_g293_user_ipv6_health_only,
    "set": "gym",
}
