"""Gym train fault: mid_g215_args_quit_and_selector_canary."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment, patch_service
from faults.utils.constants import SERVICE, SERVICE_CANARY

def inject_mid_g215_args_quit_and_selector_canary() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "args": ["-s", "quit"],
                    "workingDir": "/etc/nginx"
                }]
            }}}
        }
    )
    patch_service(SERVICE, {"spec": {"selector": {"app": "web-api", "role": "canary-only"}}})
    patch_service(SERVICE_CANARY, {"spec": {"selector": {"app": "web-api", "role": "canary-only"}}})

SCENARIO = {
    "id": "mid_g215_args_quit_and_selector_canary",
    "difficulty": "mid",
    "summary": 'nginx is signaled to quit and both Services select role=canary-only',
    "inject": inject_mid_g215_args_quit_and_selector_canary,
    "set": "gym",
}
