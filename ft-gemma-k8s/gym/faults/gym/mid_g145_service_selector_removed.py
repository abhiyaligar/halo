"""Gym train fault: mid_g145_service_selector_removed."""
from __future__ import annotations

import json
from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SERVICE

def inject_mid_g145_service_selector_removed() -> None:
    # Distinct: publishNotReadyAddresses true + sessionAffinity ClientIP + ghost selector
    # after also flipping the Deployment service name annotation (traffic dead).
    kubectl(
        "patch", "svc", SERVICE, "-n", NAMESPACE, "--type", "merge",
        "-p", json.dumps({
            "spec": {
                "selector": {"app": "web-api", "halo.dev/endpoint": "none"},
                "sessionAffinity": "ClientIP",
                "publishNotReadyAddresses": True,
            }
        }),
    )
    patch_deployment({
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/svc": "ghost-endpoint"}}}}
    })

SCENARIO = {
    "id": "mid_g145_service_selector_removed",
    "difficulty": "mid",
    "summary": "Service selector requires halo.dev/endpoint=none with ClientIP affinity",
    "inject": inject_mid_g145_service_selector_removed,
    "set": "gym",
}
