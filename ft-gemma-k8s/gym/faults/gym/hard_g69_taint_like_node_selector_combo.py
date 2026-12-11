"""Gym train fault: hard_g69_taint_like_node_selector_combo."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_g69_taint_like_node_selector_combo() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {
            "nodeSelector": {"disktype": "ssd-halo"},
            "affinity": {"nodeAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": {
                "nodeSelectorTerms": [{"matchExpressions": [{
                    "key": "topology.kubernetes.io/region",
                    "operator": "In",
                    "values": ["mars-1"]
                }]}]
            }}},
            "containers": [{"name": "web"}]
        }}}
    })

SCENARIO = {
    "id": "hard_g69_taint_like_node_selector_combo",
    "difficulty": "hard",
    "summary": 'nodeSelector + required affinity both impossible',
    "inject": inject_hard_g69_taint_like_node_selector_combo,
    "set": "gym"
}
