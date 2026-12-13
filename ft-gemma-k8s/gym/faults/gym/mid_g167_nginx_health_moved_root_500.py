"""Gym train fault: mid_g167_nginx_health_moved_root_500."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment
from faults.utils.nginx import replace_nginx_conf

def inject_mid_g167_nginx_health_moved_root_500() -> None:
    replace_nginx_conf(listen=80, health_path="/readyz", root_ok=False, restart=True)
    json_patch_deployment([
        {"op": "replace", "path": "/spec/template/spec/containers/0/readinessProbe/httpGet/path", "value": "/readyz"},
        {"op": "replace", "path": "/spec/template/spec/containers/0/livenessProbe/httpGet/path", "value": "/readyz"},
    ])

SCENARIO = {
    "id": "mid_g167_nginx_health_moved_root_500",
    "difficulty": "mid",
    "summary": 'health location moves to /readyz and probes are retargeted, while / returns 500',
    "inject": inject_mid_g167_nginx_health_moved_root_500,
    "set": "gym",
}
