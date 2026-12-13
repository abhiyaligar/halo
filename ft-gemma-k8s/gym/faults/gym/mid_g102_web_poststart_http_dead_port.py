"""Gym train fault: mid_g102_web_poststart_http_dead_port."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g102_web_poststart_http_dead_port() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "lifecycle": {
                        "postStart": {"httpGet": {"path": "/healthz", "port": 9, "scheme": "HTTP"}},
                        "preStop": {"exec": {"command": ["true"]}}
                    }
                }]
            }}}
        }
    )

SCENARIO = {
    "id": "mid_g102_web_poststart_http_dead_port",
    "difficulty": "mid",
    "summary": 'web postStart HTTP hook targets closed port 9 and preStop is also set',
    "inject": inject_mid_g102_web_poststart_http_dead_port,
    "set": "gym",
}
