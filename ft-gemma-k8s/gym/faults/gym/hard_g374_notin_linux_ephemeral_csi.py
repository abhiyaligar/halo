"""Gym train fault: hard_g374_notin_linux_ephemeral_csi."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g374_notin_linux_ephemeral_csi() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "affinity": {"nodeAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": {
                    "nodeSelectorTerms": [{
                        "matchExpressions": [{
                            "key": "kubernetes.io/os",
                            "operator": "NotIn",
                            "values": ["linux"]
                        }],
                        "matchFields": [{
                            "key": "metadata.name",
                            "operator": "NotIn",
                            "values": ["kubelet-placeholder"]
                        }]
                    }]
                }}},
                "containers": [{"name": "web"}]
            }}}
        }
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "sidecar",
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "16Mi", "ephemeral-storage": "10Ti"},
                        "limits": {"cpu": "50m", "memory": "32Mi", "ephemeral-storage": "10Ti"}
                    }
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
    "id": "hard_g374_notin_linux_ephemeral_csi",
    "difficulty": "hard",
    "summary": 'affinity excludes linux, 10Ti ephemeral-storage, and missing CSI',
    "inject": inject_hard_g374_notin_linux_ephemeral_csi,
    "set": "gym",
}
