"""Gym train fault: mid_g149_endpoints_manual_blackhole."""
from __future__ import annotations

from faults.utils.k8s import patch_service
from faults.utils.constants import NODE_PORT, SERVICE, SERVICE_CANARY

def inject_mid_g149_endpoints_manual_blackhole() -> None:
    # Distinct: swap main Service into ExternalName (breaks NodePort path) while canary stays ClusterIP.
    patch_service(SERVICE, {
        "spec": {
            "type": "ExternalName",
            "externalName": "blackhole.invalid.example",
            "ports": None,
            "selector": None,
        }
    })
    # Keep canary looking healthy to mislead diagnosis.
    patch_service(SERVICE_CANARY, {
        "spec": {"selector": {"app": "web-api"}, "ports": [{"name": "http", "port": 80, "targetPort": "http"}]}
    })

SCENARIO = {
    "id": "mid_g149_endpoints_manual_blackhole",
    "difficulty": "mid",
    "summary": "Main Service becomes ExternalName blackhole.invalid while canary still selects pods",
    "inject": inject_mid_g149_endpoints_manual_blackhole,
    "set": "gym",
}
