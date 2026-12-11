"""Eval fault: easy_02_crash_loop."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment

def inject_easy_02_crash_loop() -> None:
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {"name": "web", "command": ["/bin/sh", "-c", "echo crash; exit 1"]}
                        ]
                    }
                }
            }
        }
    )

SCENARIO = {
    "id": "easy_02_crash_loop",
    "difficulty": "easy",
    "summary": "Container command exits immediately (CrashLoopBackOff)",
    "inject": inject_easy_02_crash_loop,
    "set": "eval",
}

