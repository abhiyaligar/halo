"""Gym train fault: mid_g128_spread_min_domains_rack."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g128_spread_min_domains_rack() -> None:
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

SCENARIO = {
    "id": "mid_g128_spread_min_domains_rack",
    "difficulty": "mid",
    "summary": 'topology spread DoNotSchedule requires 8 halo.dev/rack domains',
    "inject": inject_mid_g128_spread_min_domains_rack,
    "set": "gym",
}
