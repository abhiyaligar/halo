"""Gym train fault: mid_g14_args_invalid_nginx."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_g14_args_invalid_nginx() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "args": ["-c", "/etc/nginx/missing.conf"]
        }]}}}
    })

SCENARIO = {
    "id": "mid_g14_args_invalid_nginx",
    "difficulty": "mid",
    "summary": 'nginx args point at missing config → CrashLoop',
    "inject": inject_mid_g14_args_invalid_nginx,
    "set": "gym"
}
