"""Gym train fault: hard_g54_probe_80_listen_8080."""
from __future__ import annotations
from faults.utils.nginx import replace_nginx_conf
from faults.utils.k8s import json_patch_deployment

def inject_hard_g54_probe_80_listen_8080() -> None:
    replace_nginx_conf(listen=8080, restart=False)
    json_patch_deployment([
        {"op": "replace", "path": "/spec/template/spec/containers/0/ports",
         "value": [{"name": "http", "containerPort": 8080}]},
    ])

SCENARIO = {
    "id": "hard_g54_probe_80_listen_8080",
    "difficulty": "hard",
    "summary": 'Listen 8080 but probes still on port 80',
    "inject": inject_hard_g54_probe_80_listen_8080,
    "set": "gym"
}
