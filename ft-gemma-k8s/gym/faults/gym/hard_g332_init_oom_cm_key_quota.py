"""Gym train fault: hard_g332_init_oom_cm_key_quota."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g332_init_oom_cm_key_quota() -> None:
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
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/env/-",
                "value": {
                    "name": "APP_MODE",
                    "valueFrom": {"configMapKeyRef": {"name": "app-config", "key": "APP_MODE", "optional": False}},
                },
            },
            {
                "op": "add",
                "path": "/spec/template/spec/initContainers/0/env",
                "value": [{
                    "name": "BOOT_WELCOME",
                    "valueFrom": {"configMapKeyRef": {"name": "app-config", "key": "BOOT_MSG", "optional": False}},
                }],
            }
        ]
    )
    parts = []
    parts.append("apiVersion: v1\n")
    parts.append("kind: ResourceQuota\n")
    parts.append("metadata:\n  name: prod-quota\n")
    parts.append(f"  namespace: {NAMESPACE}\n")
    parts.append("spec:\n  hard:\n    requests.memory: 32Mi\n    limits.memory: 48Mi\n")
    apply_yaml("".join(parts))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/quota": "mem"}}}}})

SCENARIO = {
    "id": "hard_g332_init_oom_cm_key_quota",
    "difficulty": "hard",
    "summary": 'init OOMs, BOOT_MSG key is missing, and memory quota is 32Mi',
    "inject": inject_hard_g332_init_oom_cm_key_quota,
    "set": "gym",
}
