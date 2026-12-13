"""Gym train fault: hard_g372_cm_keys_ratio_daemon."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g372_cm_keys_ratio_daemon() -> None:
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
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/command",
                "value": ["nginx", "-g", "daemon on;"],
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/args",
                "value": ["-g", "daemon on;"],
            }
        ]
    )

SCENARIO = {
    "id": "hard_g372_cm_keys_ratio_daemon",
    "difficulty": "hard",
    "summary": 'missing BOOT_MSG, illegal limit ratio, and daemonizing nginx',
    "inject": inject_hard_g372_cm_keys_ratio_daemon,
    "set": "gym",
}
