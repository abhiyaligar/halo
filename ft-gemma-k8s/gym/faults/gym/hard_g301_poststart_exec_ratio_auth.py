"""Gym train fault: hard_g301_poststart_exec_ratio_auth."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g301_poststart_exec_ratio_auth() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "lifecycle": {"postStart": {"exec": {"command": ["sh", "-c", "exit 1"]}}}
                }]
            }}}
        }
    )
    apply_yaml(
        f"apiVersion: v1\nkind: LimitRange\nmetadata:\n  name: ratio\n  namespace: {NAMESPACE}\n"
        "spec:\n  limits:\n    - type: Container\n      maxLimitRequestRatio:\n        memory: 1\n        cpu: 1\n"
    )
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "resources": {
                "requests": {"cpu": "50m", "memory": "64Mi"},
                "limits": {"cpu": "200m", "memory": "128Mi"},
            },
        }]}}}
    })
    conf = """
server {
  listen 80;
  location /healthz { return 200 'ok'; }
  location / {
    auth_basic "halo";
    auth_basic_user_file /etc/nginx/missing.htpasswd;
  }
}
"""
    data_lines = ["    " + ln for ln in conf.strip().splitlines()]
    manifest_lines = [
        "apiVersion: v1",
        "kind: ConfigMap",
        "metadata:",
        f"  name: {CONFIGMAP_NGINX}",
        f"  namespace: {NAMESPACE}",
        "data:",
        "  default.conf: |",
        *data_lines,
    ]
    apply_yaml("\n".join(manifest_lines))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/nginx": "auth-basic"}}}}})

SCENARIO = {
    "id": "hard_g301_poststart_exec_ratio_auth",
    "difficulty": "hard",
    "summary": 'postStart exits, illegal limit ratio, and auth_basic',
    "inject": inject_hard_g301_poststart_exec_ratio_auth,
    "set": "gym",
}
