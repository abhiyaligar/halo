"""Gym train fault: mid_g201_deadline_and_startup_file."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g201_deadline_and_startup_file() -> None:
    # Distinct from mid_g107 file-startup: TCP startupProbe on closed port 9 forever.
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/startupProbe",
                "value": {
                    "tcpSocket": {"port": 9},
                    "failureThreshold": 6,
                    "periodSeconds": 2,
                    "timeoutSeconds": 1,
                    "initialDelaySeconds": 0,
                },
            }
        ]
    )

SCENARIO = {
    "id": "mid_g201_deadline_and_startup_file",
    "difficulty": "mid",
    "summary": "Startup TCP probe forever dials closed port 9 so Ready never happens",
    "inject": inject_mid_g201_deadline_and_startup_file,
    "set": "gym",
}
