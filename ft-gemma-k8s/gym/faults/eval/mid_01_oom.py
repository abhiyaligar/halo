"""Eval fault: mid_01_oom."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_mid_01_oom() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "command": [
                                    "/bin/sh",
                                    "-c",
                                    "dd if=/dev/zero of=/dev/shm/blob bs=1M count=64; sleep 3600",
                                ],
                                "resources": {
                                    "requests": {"memory": "32Mi"},
                                    "limits": {"memory": "32Mi"},
                                },
                            }
                        ]
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "mid_01_oom",
    "difficulty": "mid",
    "summary": "Memory limit too low; container OOMs",
    "inject": inject_mid_01_oom,
    "set": "eval",
}

