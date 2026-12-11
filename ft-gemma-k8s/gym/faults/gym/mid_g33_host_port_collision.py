"""Gym train fault: mid_g33_host_port_collision."""
from __future__ import annotations
from faults.utils.k8s import json_patch_deployment

def inject_mid_g33_host_port_collision() -> None:
    json_patch_deployment([{
        "op": "replace",
        "path": "/spec/template/spec/containers/0/ports",
        "value": [{"name": "http", "containerPort": 80, "hostPort": 80}]
    }])

SCENARIO = {
    "id": "mid_g33_host_port_collision",
    "difficulty": "mid",
    "summary": 'hostPort 80 on web container → scheduling / port conflict',
    "inject": inject_mid_g33_host_port_collision,
    "set": "gym"
}
