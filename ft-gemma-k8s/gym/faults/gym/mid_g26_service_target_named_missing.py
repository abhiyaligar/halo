"""Gym train fault: mid_g26_service_target_named_missing."""
from __future__ import annotations
from faults.utils.k8s import patch_service
from faults.utils.constants import SERVICE, NODE_PORT

def inject_mid_g26_service_target_named_missing() -> None:
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "http2", "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "mid_g26_service_target_named_missing",
    "difficulty": "mid",
    "summary": 'Service targetPort name http2 does not exist on pod',
    "inject": inject_mid_g26_service_target_named_missing,
    "set": "gym"
}
