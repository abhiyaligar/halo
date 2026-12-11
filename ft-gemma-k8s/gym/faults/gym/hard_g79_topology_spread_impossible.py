"""Gym train fault: hard_g79_topology_spread_impossible."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_g79_topology_spread_impossible() -> None:
    patch_deployment({
        "spec": {"replicas": 1, "template": {"spec": {
            "topologySpreadConstraints": [{
                "maxSkew": 1,
                "topologyKey": "topology.kubernetes.io/zone",
                "whenUnsatisfiable": "DoNotSchedule",
                "labelSelector": {"matchLabels": {"app": "web-api"}},
                "minDomains": 3
            }],
            "containers": [{"name": "web"}]
        }}}
    })

SCENARIO = {
    "id": "hard_g79_topology_spread_impossible",
    "difficulty": "hard",
    "summary": 'topologySpreadConstraints maxSkew 1 when hostname unique impossible for 1 replica? use DoNotSchedule with missing label',
    "inject": inject_hard_g79_topology_spread_impossible,
    "set": "gym"
}
