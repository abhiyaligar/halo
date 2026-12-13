"""Gym train fault: hard_g376_init_never_health_only_cpu."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g376_init_never_health_only_cpu() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "initContainers": [{
                    "name": "bootstrap",
                    "image": "nginx:init-never-local",
                    "imagePullPolicy": "Never",
                    "command": ["true"]
                }]
            }}}
        }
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
    apply_yaml(
        "apiVersion: v1\nkind: ResourceQuota\nmetadata:\n  name: prod-quota\n  namespace: "
        + NAMESPACE
        + "\nspec:\n  hard:\n    requests.cpu: 20m\n    limits.cpu: 50m\n"
    )
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "resources": {
                "requests": {"cpu": "40m", "memory": "64Mi"},
                "limits": {"cpu": "40m", "memory": "128Mi"},
            },
        }]}}}
    })

SCENARIO = {
    "id": "hard_g376_init_never_health_only_cpu",
    "difficulty": "hard",
    "summary": 'init Never-pull, exact /healthz only, and CPU quota',
    "inject": inject_hard_g376_init_never_health_only_cpu,
    "set": "gym",
}
