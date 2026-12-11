"""Eval fault: mid_10_command_args."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_10_command_args() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "command": ["nginx"],
                                "args": ["-t", "-c", "/etc/nginx/missing.conf"],
                            }
                        ]
                    }
                }
            }
        }
    )


# --- Hard (10) ---

SCENARIO = {
    "id": "mid_10_command_args",
    "difficulty": "mid",
    "summary": "nginx started with invalid config args",
    "inject": inject_mid_10_command_args,
    "set": "eval",
}

