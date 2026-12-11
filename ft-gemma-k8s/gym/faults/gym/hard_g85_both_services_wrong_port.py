"""Gym train fault: hard_g85_both_services_wrong_port."""
from __future__ import annotations
from faults.utils.k8s import patch_service
from faults.utils.constants import SERVICE, SERVICE_CANARY, NODE_PORT

def inject_hard_g85_both_services_wrong_port() -> None:
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": 8080, "nodePort": NODE_PORT
    }]}})
    patch_service(SERVICE_CANARY, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": 8081
    }]}})

SCENARIO = {
    "id": "hard_g85_both_services_wrong_port",
    "difficulty": "hard",
    "summary": 'Main and canary Services both wrong targetPort',
    "inject": inject_hard_g85_both_services_wrong_port,
    "set": "gym"
}
