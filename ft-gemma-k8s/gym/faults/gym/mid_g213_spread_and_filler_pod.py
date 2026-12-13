"""Gym train fault: mid_g213_spread_and_filler_pod."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g213_spread_and_filler_pod() -> None:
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
                }],
            }
        ]
    )

SCENARIO = {
    "id": "mid_g213_spread_and_filler_pod",
    "difficulty": "mid",
    "summary": "topologySpread DoNotSchedule on missing halo.dev/rack domains blocks scheduling",
    "inject": inject_mid_g213_spread_and_filler_pod,
    "set": "gym",
}
