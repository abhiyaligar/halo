"""Gym train fault: mid_g200_affinity_and_ephemeral."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g200_affinity_and_ephemeral() -> None:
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

SCENARIO = {
    "id": "mid_g200_affinity_and_ephemeral",
    "difficulty": "mid",
    "summary": 'node affinity excludes linux and the sidecar requests 10Ti ephemeral-storage',
    "inject": inject_mid_g200_affinity_and_ephemeral,
    "set": "gym",
}
