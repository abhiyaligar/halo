"""Gym train fault: hard_g382_envfrom_quota_mem_init."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g382_envfrom_quota_mem_init() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "envFrom": [
                        {"configMapRef": {"name": "app-config"}},
                        {"secretRef": {"name": "app-secret-v2", "optional": False}}
                    ]
                }]
            }}}
        }
    )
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

SCENARIO = {
    "id": "hard_g382_envfrom_quota_mem_init",
    "difficulty": "hard",
    "summary": 'missing envFrom secret, 32Mi memory quota, and init memory bomb',
    "inject": inject_hard_g382_envfrom_quota_mem_init,
    "set": "gym",
}
