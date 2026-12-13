"""Gym train fault: hard_g359_test_args_ipv6_app_cm."""
from __future__ import annotations

import json
from faults.utils.k8s import json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_APP, CONFIGMAP_NGINX, NAMESPACE
from faults.utils.nginx import replace_nginx_conf

def inject_hard_g359_test_args_ipv6_app_cm() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "args": ["-t", "-c", "/etc/nginx/conf.d/default.conf"],
                    "workingDir": "/tmp",
                    "imagePullPolicy": "IfNotPresent"
                }]
            }}}
        }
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
    kubectl("delete", "configmap", CONFIGMAP_APP, "-n", NAMESPACE, "--wait=false", "--ignore-not-found=true")
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/cm-gone": "app-config"}},
    ])

SCENARIO = {
    "id": "hard_g359_test_args_ipv6_app_cm",
    "difficulty": "hard",
    "summary": 'nginx -t, IPv6-only listen, and app-config deleted',
    "inject": inject_hard_g359_test_args_ipv6_app_cm,
    "set": "gym",
}
