"""Eval fault: hard_08_affinity_impossible."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_hard_08_affinity_impossible() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "affinity": {
                            "nodeAffinity": {
                                "requiredDuringSchedulingIgnoredDuringExecution": {
                                    "nodeSelectorTerms": [
                                        {
                                            "matchExpressions": [
                                                {
                                                    "key": "halo.fault/zone",
                                                    "operator": "In",
                                                    "values": ["nowhere"],
                                                }
                                            ]
                                        }
                                    ]
                                }
                            }
                        },
                        "containers": [{"name": "web"}],
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "hard_08_affinity_impossible",
    "difficulty": "hard",
    "summary": "Required nodeAffinity cannot be satisfied",
    "inject": inject_hard_08_affinity_impossible,
    "set": "eval",
}

