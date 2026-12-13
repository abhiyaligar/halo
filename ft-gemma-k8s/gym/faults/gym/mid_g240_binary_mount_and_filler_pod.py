"""Gym train fault: mid_g240_binary_mount_and_filler_pod."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE
from faults.utils.nginx import replace_nginx_conf

def inject_mid_g240_binary_mount_and_filler_pod() -> None:
    # Distinct from mid_g135 binary mask: poison nginx default.conf with rewrite loop
    # AND pin Service to a ghost version label.
    replace_nginx_conf(listen=80, root_ok=True, restart=False)
    apply_yaml(f"""
apiVersion: v1
kind: ConfigMap
metadata:
  name: nginx-config
  namespace: {NAMESPACE}
data:
  default.conf: |
    server {{
      listen 80;
      location / {{
        rewrite ^ / permanent;
      }}
      location /healthz {{
        return 200 'ok';
      }}
    }}
""")
    patch_deployment({
        "spec": {
            "template": {
                "metadata": {"annotations": {"halo.fault/nginx": "rewrite-loop"}},
                "spec": {"containers": [{"name": "web"}]},
            }
        }
    })

SCENARIO = {
    "id": "mid_g240_binary_mount_and_filler_pod",
    "difficulty": "mid",
    "summary": "nginx rewrite loop on / while /healthz stays 200 (Ready but NodePort / hangs)",
    "inject": inject_mid_g240_binary_mount_and_filler_pod,
    "set": "gym",
}
