"""Gym train fault: hard_g282_sidecar_liveness_hostpath_quota_cpu."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g282_sidecar_liveness_hostpath_quota_cpu() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/1/livenessProbe",
                "value": {"exec": {"command": ["false"]}, "periodSeconds": 2, "failureThreshold": 1, "timeoutSeconds": 1},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/1/startupProbe",
                "value": {"tcpSocket": {"port": 1}, "failureThreshold": 1, "periodSeconds": 1},
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "missing-dir", "hostPath": {"path": "/var/lib/halo-missing-dir", "type": "Directory"}},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/volumeMounts/-",
                "value": {"name": "missing-dir", "mountPath": "/mnt/halo-missing"},
            }
        ]
    )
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
    "id": "hard_g282_sidecar_liveness_hostpath_quota_cpu",
    "difficulty": "hard",
    "summary": 'failing sidecar probes, missing hostPath, and CPU quota',
    "inject": inject_hard_g282_sidecar_liveness_hostpath_quota_cpu,
    "set": "gym",
}
