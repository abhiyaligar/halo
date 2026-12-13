"""Gym train fault: mid_g104_sidecar_poststart_and_prestop."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g104_sidecar_poststart_and_prestop() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/1/lifecycle",
                "value": {
                    "postStart": {"exec": {"command": ["sh", "-c", "exit 7"]}},
                    "preStop": {"httpGet": {"path": "/", "port": 1, "scheme": "HTTP"}},
                },
            }
        ]
    )

SCENARIO = {
    "id": "mid_g104_sidecar_poststart_and_prestop",
    "difficulty": "mid",
    "summary": 'sidecar postStart exits and preStop HTTP hits a closed port',
    "inject": inject_mid_g104_sidecar_poststart_and_prestop,
    "set": "gym",
}
