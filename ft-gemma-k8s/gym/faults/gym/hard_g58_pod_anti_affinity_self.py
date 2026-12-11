"""Gym train fault: hard_g58_pod_anti_affinity_self."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_g58_pod_anti_affinity_self() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {
            "affinity": {"nodeAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": {
                "nodeSelectorTerms": [{"matchExpressions": [{
                    "key": "halo.bench/disk",
                    "operator": "In",
                    "values": ["nvme-halo"]
                }]}]
            }}},
            "containers": [{"name": "web"}]
        }}}
    })

SCENARIO = {
    "id": "hard_g58_pod_anti_affinity_self",
    "difficulty": "hard",
    "summary": 'Required nodeAffinity for label disk=nvme-halo that no node has',
    "inject": inject_hard_g58_pod_anti_affinity_self,
    "set": "gym"
}
