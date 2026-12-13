"""Gym train fault: hard_g253_mem_quota_init_bomb_cm."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g253_mem_quota_init_bomb_cm() -> None:
    parts = []
    parts.append("apiVersion: v1\n")
    parts.append("kind: ResourceQuota\n")
    parts.append("metadata:\n  name: prod-quota\n")
    parts.append(f"  namespace: {NAMESPACE}\n")
    parts.append("spec:\n  hard:\n    requests.memory: 32Mi\n    limits.memory: 48Mi\n")
    apply_yaml("".join(parts))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/quota": "mem"}}}}})
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "initContainers": [{
                    "name": "bootstrap",
                    "command": ["sh", "-c", "blob=x; while true; do blob=$blob$blob; done"],
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "8Mi"},
                        "limits": {"cpu": "50m", "memory": "8Mi"}
                    }
                }]
            }}}
        }
    )
    kubectl("delete", "configmap", CONFIGMAP_NGINX, "-n", NAMESPACE, "--wait=true")
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/cm-gone": "nginx"}}}}})

SCENARIO = {
    "id": "hard_g253_mem_quota_init_bomb_cm",
    "difficulty": "hard",
    "summary": 'memory quota is 32Mi, init allocates until OOM, and nginx-config is deleted',
    "inject": inject_hard_g253_mem_quota_init_bomb_cm,
    "set": "gym",
}
