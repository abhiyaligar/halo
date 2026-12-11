"""Gym train fault: hard_g83_svc_nodeport_change."""
from __future__ import annotations
from faults.utils.k8s import patch_service
from faults.utils.constants import SERVICE

def inject_hard_g83_svc_nodeport_change() -> None:
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "http", "nodePort": 30081
    }]}})

SCENARIO = {
    "id": "hard_g83_svc_nodeport_change",
    "difficulty": "hard",
    "summary": 'Service nodePort moved away from 30080 verifier expects',
    "inject": inject_hard_g83_svc_nodeport_change,
    "set": "gym"
}
