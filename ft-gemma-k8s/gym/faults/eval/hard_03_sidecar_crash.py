"""Eval fault: hard_03_sidecar_crash."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment
from faults.utils.constants import BUSYBOX

def inject_hard_03_sidecar_crash() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {"name": "web"},
                            {
                                "name": "sidecar",
                                "image": BUSYBOX,
                                "command": ["sh", "-c", "echo sidecar-crash; exit 1"],
                            },
                        ]
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "hard_03_sidecar_crash",
    "difficulty": "hard",
    "summary": "Sidecar container crash-loops; pod not Ready",
    "inject": inject_hard_03_sidecar_crash,
    "set": "eval",
}

