"""Gym train fault: hard_g341_job_mode_ipv6."""
from __future__ import annotations

import json
from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE
from faults.utils.nginx import replace_nginx_conf

def inject_hard_g341_job_mode_ipv6() -> None:
    apply_yaml(f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    pods: "1"
""")
    apply_yaml(f"""
apiVersion: batch/v1
kind: Job
metadata:
  name: quota-anchor
  namespace: {NAMESPACE}
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: hold
          image: nginx:1.25-alpine
          command: ["sleep", "600"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 50m
              memory: 32Mi
""")
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/quota": "job-holds-slot"}}}}})
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {"runAsUser": 101, "runAsGroup": 101, "fsGroup": 65534},
                "volumes": [
                    {"name": "nginx-conf", "configMap": {"name": "nginx-config", "defaultMode": 0o000}},
                    {"name": "shared", "emptyDir": {}},
                    {"name": "token", "secret": {"secretName": "app-secret", "defaultMode": 0o000}},
                ],
                "containers": [{
                    "name": "web",
                    "command": ["sh", "-c", "cat /etc/nginx/conf.d/default.conf >/dev/null && exec nginx -g 'daemon off;'"],
                    "securityContext": {"runAsUser": 101}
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

SCENARIO = {
    "id": "hard_g341_job_mode_ipv6",
    "difficulty": "hard",
    "summary": 'Job holds quota, mode 000 uid 101, and IPv6-only listen',
    "inject": inject_hard_g341_job_mode_ipv6,
    "set": "gym",
}
