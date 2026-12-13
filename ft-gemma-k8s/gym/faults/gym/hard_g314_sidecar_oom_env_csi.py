"""Gym train fault: hard_g314_sidecar_oom_env_csi."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g314_sidecar_oom_env_csi() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/1/command",
                "value": ["sh", "-c", "blob=z; while true; do blob=$blob$blob; done"],
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/1/resources",
                "value": {
                    "requests": {"cpu": "10m", "memory": "8Mi"},
                    "limits": {"cpu": "50m", "memory": "8Mi"},
                },
            }
        ]
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "sidecar",
                    "envFrom": [{"secretRef": {"name": "sidecar-secrets", "optional": False}}],
                    "env": [{"name": "SIDECAR_MODE", "value": "required"}]
                }]
            }}}
        }
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "csi-missing", "csi": {"driver": "halo.missing.csi", "volumeAttributes": {"id": "none"}}},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/volumeMounts/-",
                "value": {"name": "csi-missing", "mountPath": "/mnt/csi", "readOnly": True},
            }
        ]
    )

SCENARIO = {
    "id": "hard_g314_sidecar_oom_env_csi",
    "difficulty": "hard",
    "summary": 'sidecar OOMs, its envFrom secret is missing, and a CSI volume cannot attach',
    "inject": inject_hard_g314_sidecar_oom_env_csi,
    "set": "gym",
}
