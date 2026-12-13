"""Gym train fault: hard_g328_binary_mount_liveness_sleep_ratio."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g328_binary_mount_liveness_sleep_ratio() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/volumeMounts/0",
                "value": {
                    "name": "nginx-conf",
                    "mountPath": "/usr/sbin/nginx",
                    "subPath": "default.conf",
                    "readOnly": True,
                },
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/livenessProbe",
                "value": {
                    "exec": {"command": ["sleep", "30"]},
                    "timeoutSeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1,
                    "initialDelaySeconds": 2,
                    "successThreshold": 1,
                },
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

SCENARIO = {
    "id": "hard_g328_binary_mount_liveness_sleep_ratio",
    "difficulty": "hard",
    "summary": 'binary masked, liveness sleep timeout, and illegal limit ratio',
    "inject": inject_hard_g328_binary_mount_liveness_sleep_ratio,
    "set": "gym",
}
