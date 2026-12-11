"""Gym train fault: mid_g29_node_selector_zone."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g29_node_selector_zone() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {
            "nodeSelector": {"topology.kubernetes.io/zone": "no-such-zone"},
            "containers": [{"name": "web"}]
        }}}
    })

SCENARIO = {
    "id": "mid_g29_node_selector_zone",
    "difficulty": "mid",
    "summary": 'nodeSelector topology.kubernetes.io/zone=no-such-zone',
    "inject": inject_mid_g29_node_selector_zone,
    "set": "gym"
}
