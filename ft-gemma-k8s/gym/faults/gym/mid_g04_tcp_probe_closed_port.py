"""Gym train fault: mid_g04_tcp_probe_closed_port."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment


def inject_mid_g04_tcp_probe_closed_port() -> None:
    # JSON replace required: strategic merge cannot swap httpGet → tcpSocket.
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "tcpSocket": {"port": 81},
                    "initialDelaySeconds": 1,
                    "periodSeconds": 2,
                    "failureThreshold": 1
                }
            }
        ]
    )


SCENARIO = {
    "id": "mid_g04_tcp_probe_closed_port",
    "difficulty": "mid",
    "summary": "TCP readiness probe against closed port 81",
    "inject": inject_mid_g04_tcp_probe_closed_port,
    "set": "gym"
}
