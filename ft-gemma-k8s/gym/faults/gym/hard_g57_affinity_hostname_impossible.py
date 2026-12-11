"""Gym train fault: hard_g57_affinity_hostname_impossible."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_g57_affinity_hostname_impossible() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {
            "affinity": {"nodeAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": {
                "nodeSelectorTerms": [{"matchExpressions": [{
                    "key": "kubernetes.io/hostname",
                    "operator": "In",
                    "values": ["node-that-does-not-exist"]
                }]}]
            }}},
            "containers": [{"name": "web"}]
        }}}
    })

SCENARIO = {
    "id": "hard_g57_affinity_hostname_impossible",
    "difficulty": "hard",
    "summary": 'requiredDuringScheduling affinity to missing hostname',
    "inject": inject_hard_g57_affinity_hostname_impossible,
    "set": "gym"
}
