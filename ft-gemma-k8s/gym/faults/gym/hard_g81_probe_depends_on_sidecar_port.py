"""Gym train fault: hard_g81_probe_depends_on_sidecar_port."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment


def inject_hard_g81_probe_depends_on_sidecar_port() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "tcpSocket": {"port": 9090},
                    "initialDelaySeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1
                }
            }
        ]
    )


SCENARIO = {
    "id": "hard_g81_probe_depends_on_sidecar_port",
    "difficulty": "hard",
    "summary": "Readiness probes sidecar port that is not listening",
    "inject": inject_hard_g81_probe_depends_on_sidecar_port,
    "set": "gym"
}
