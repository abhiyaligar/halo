"""Gym train fault: mid_g144_service_protocol_udp."""
from __future__ import annotations

from faults.utils.k8s import patch_service
from faults.utils.constants import NODE_PORT, SERVICE

def inject_mid_g144_service_protocol_udp() -> None:
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "http", "nodePort": NODE_PORT, "protocol": "UDP"
    }]}})

SCENARIO = {
    "id": "mid_g144_service_protocol_udp",
    "difficulty": "mid",
    "summary": 'NodePort port protocol is UDP, so HTTP checks never complete',
    "inject": inject_mid_g144_service_protocol_udp,
    "set": "gym",
}
