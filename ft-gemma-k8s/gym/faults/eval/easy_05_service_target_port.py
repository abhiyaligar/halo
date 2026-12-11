"""Eval fault: easy_05_service_target_port."""
from __future__ import annotations
from faults.utils.k8s import patch_service
from faults.utils.constants import SERVICE, NODE_PORT

def inject_easy_05_service_target_port() -> None:
    patch_service(SERVICE, {"spec": {"ports": [{"name": "http", "port": 80, "targetPort": 8080, "nodePort": NODE_PORT}]}})


# --- Mid (10) ---

SCENARIO = {
    "id": "easy_05_service_target_port",
    "difficulty": "easy",
    "summary": "Service targetPort does not match container port",
    "inject": inject_easy_05_service_target_port,
    "set": "eval",
}

