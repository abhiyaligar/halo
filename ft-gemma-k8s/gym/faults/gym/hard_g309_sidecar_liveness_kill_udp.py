"""Gym train fault: hard_g309_sidecar_liveness_kill_udp."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment, patch_service
from faults.utils.constants import NODE_PORT, SERVICE

def inject_hard_g309_sidecar_liveness_kill_udp() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/1/livenessProbe",
                "value": {"exec": {"command": ["false"]}, "periodSeconds": 2, "failureThreshold": 1, "timeoutSeconds": 1},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/1/startupProbe",
                "value": {"tcpSocket": {"port": 1}, "failureThreshold": 1, "periodSeconds": 1},
            }
        ]
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "shareProcessNamespace": True,
                "containers": [{
                    "name": "sidecar",
                    "command": ["sh", "-c", "sleep 4; kill -TERM 1; sleep 3600"],
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "16Mi"},
                        "limits": {"cpu": "50m", "memory": "32Mi"}
                    }
                }]
            }}}
        }
    )
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "http", "nodePort": NODE_PORT, "protocol": "UDP"
    }]}})

SCENARIO = {
    "id": "hard_g309_sidecar_liveness_kill_udp",
    "difficulty": "hard",
    "summary": 'sidecar probes fail, sidecar kills pid 1, and the Service is UDP',
    "inject": inject_hard_g309_sidecar_liveness_kill_udp,
    "set": "gym",
}
