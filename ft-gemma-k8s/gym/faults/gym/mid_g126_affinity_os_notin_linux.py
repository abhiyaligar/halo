"""Gym train fault: mid_g126_affinity_os_notin_linux."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g126_affinity_os_notin_linux() -> None:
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

SCENARIO = {
    "id": "mid_g126_affinity_os_notin_linux",
    "difficulty": "mid",
    "summary": 'required nodeAffinity excludes linux and matchFields excludes a fake node name',
    "inject": inject_mid_g126_affinity_os_notin_linux,
    "set": "gym",
}
