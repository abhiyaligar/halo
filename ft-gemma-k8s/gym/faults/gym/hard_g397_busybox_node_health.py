"""Gym train fault: hard_g397_busybox_node_health."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import BUSYBOX, CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g397_busybox_node_health() -> None:
    from faults.utils.constants import BUSYBOX
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "image": BUSYBOX,
            "imagePullPolicy": "IfNotPresent",
            "command": ["sleep", "3600"],
            "args": []
        }]}}}
    })
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/nodeName",
                "value": "halo-no-such-worker",
            },
            {
                "op": "add",
                "path": "/spec/template/spec/tolerations",
                "value": [{"key": "halo", "operator": "Equal", "value": "block", "effect": "NoSchedule"}],
            }
        ]
    )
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
    "id": "hard_g397_busybox_node_health",
    "difficulty": "hard",
    "summary": 'busybox image, fake nodeName, and exact /healthz only',
    "inject": inject_hard_g397_busybox_node_health,
    "set": "gym",
}
