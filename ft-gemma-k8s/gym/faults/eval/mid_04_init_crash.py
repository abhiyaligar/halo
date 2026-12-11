"""Eval fault: mid_04_init_crash."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment
from faults.utils.constants import BUSYBOX

def inject_mid_04_init_crash() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "initContainers": [
                            {
                                "name": "bootstrap",
                                "image": BUSYBOX,
                                "command": ["sh", "-c", "echo init-fail; exit 1"],
                                "resources": {
                                    "requests": {"cpu": "10m", "memory": "16Mi"},
                                    "limits": {"cpu": "50m", "memory": "32Mi"},
                                },
                            }
                        ],
                        "containers": [{"name": "web"}],
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "mid_04_init_crash",
    "difficulty": "mid",
    "summary": "Init container crashes before main starts",
    "inject": inject_mid_04_init_crash,
    "set": "eval",
}

