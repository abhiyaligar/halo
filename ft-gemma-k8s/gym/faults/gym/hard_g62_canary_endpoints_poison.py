"""Gym train fault: hard_g62_canary_endpoints_poison."""
from __future__ import annotations
from faults.utils.k8s import patch_service, patch_deployment
from faults.utils.constants import SERVICE, SERVICE_CANARY

def inject_hard_g62_canary_endpoints_poison() -> None:
    patch_deployment({
        "spec": {"template": {"metadata": {"labels": {"app": "web-api", "tier": "api", "track": "prod"}},
                 "spec": {"containers": [{"name": "web"}]}}}
    })
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "track": "canary"}}})
    patch_service(SERVICE_CANARY, {"spec": {"selector": {"app": "web-api", "track": "canary"}}})

SCENARIO = {
    "id": "hard_g62_canary_endpoints_poison",
    "difficulty": "hard",
    "summary": 'Canary Service + main Service both select wrong track label',
    "inject": inject_hard_g62_canary_endpoints_poison,
    "set": "gym"
}
