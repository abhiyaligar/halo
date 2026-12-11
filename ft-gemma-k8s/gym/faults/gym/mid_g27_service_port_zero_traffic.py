"""Gym train fault: mid_g27_service_port_zero_traffic."""
from __future__ import annotations
from faults.utils.k8s import patch_service
from faults.utils.constants import SERVICE, NODE_PORT

def inject_mid_g27_service_port_zero_traffic() -> None:
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": 8080, "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "mid_g27_service_port_zero_traffic",
    "difficulty": "mid",
    "summary": 'Service targetPort 8080 while container listens 80',
    "inject": inject_mid_g27_service_port_zero_traffic,
    "set": "gym"
}
