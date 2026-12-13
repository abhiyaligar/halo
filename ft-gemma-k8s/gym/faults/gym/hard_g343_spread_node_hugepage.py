"""Gym train fault: hard_g343_spread_node_hugepage."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_hard_g343_spread_node_hugepage() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/topologySpreadConstraints",
                "value": [{
                    "maxSkew": 1,
                    "minDomains": 8,
                    "topologyKey": "halo.dev/rack",
                    "whenUnsatisfiable": "DoNotSchedule",
                    "labelSelector": {"matchLabels": {"app": "web-api"}},
                    "matchLabelKeys": ["pod-template-hash"],
                }],
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/nodeName",
                "value": "halo-no-such-worker",
            },
            {
                "op": "add",
                "path": "/spec/template/spec/tolerations",
                "value": [{"key": "halo", "operator": "Equal", "value": "block", "effect": "NoSchedule"}],
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/resources",
                "value": {
                    "requests": {"cpu": "50m", "memory": "64Mi", "hugepages-2Mi": "64Mi"},
                    "limits": {"cpu": "200m", "memory": "128Mi", "hugepages-2Mi": "64Mi"},
                },
            }
        ]
    )

SCENARIO = {
    "id": "hard_g343_spread_node_hugepage",
    "difficulty": "hard",
    "summary": 'rack spread, fake nodeName, and hugepages',
    "inject": inject_hard_g343_spread_node_hugepage,
    "set": "gym",
}
