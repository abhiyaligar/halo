"""Gym train fault: hard_g310_spread_notin_holder."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g310_spread_notin_holder() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/topologySpreadConstraints",
                "value": [{
                    "maxSkew": 1,
                    "minDomains": 4,
                    "topologyKey": "halo.dev/rack",
                    "whenUnsatisfiable": "DoNotSchedule",
                    "labelSelector": {"matchLabels": {"app": "web-api"}},
                }],
            }
        ]
    )
    patch_deployment({
        "spec": {"template": {"spec": {
            "affinity": {"nodeAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": {
                "nodeSelectorTerms": [{
                    "matchExpressions": [{
                        "key": "kubernetes.io/os",
                        "operator": "NotIn",
                        "values": ["linux"],
                    }]
                }]
            }}},
            "containers": [{"name": "web"}],
        }}}
    })

SCENARIO = {
    "id": "hard_g310_spread_notin_holder",
    "difficulty": "hard",
    "summary": "nodeAffinity NotIn linux plus topologySpread on missing rack label",
    "inject": inject_hard_g310_spread_notin_holder,
    "set": "gym",
}
