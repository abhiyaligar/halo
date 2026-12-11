"""Gym train fault: mid_g50_resource_limit_below_request."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment


def inject_mid_g50_resource_limit_below_request() -> None:
    # API allows equal request/limit; use impossible nodeSelector after tiny limit
    # so the rollout leaves no Ready serving pod (Recreate).
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "nodeSelector": {"halo.bench/needs": "impossible"},
                        "containers": [
                            {
                                "name": "web",
                                "resources": {
                                    "requests": {"cpu": "50m", "memory": "64Mi"},
                                    "limits": {"cpu": "50m", "memory": "64Mi"}
                                }
                            }
                        ]
                    }
                }
            }
        }
    )


SCENARIO = {
    "id": "mid_g50_resource_limit_below_request",
    "difficulty": "mid",
    "summary": "Recreate rollout with impossible nodeSelector (unschedulable replacement)",
    "inject": inject_mid_g50_resource_limit_below_request,
    "set": "gym"
}
