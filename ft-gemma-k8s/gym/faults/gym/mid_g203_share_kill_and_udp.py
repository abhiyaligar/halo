"""Gym train fault: mid_g203_share_kill_and_udp."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment, patch_service
from faults.utils.constants import NODE_PORT, SERVICE

def inject_mid_g203_share_kill_and_udp() -> None:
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
    "id": "mid_g203_share_kill_and_udp",
    "difficulty": "mid",
    "summary": 'sidecar kills pid 1 and the Service protocol is UDP',
    "inject": inject_mid_g203_share_kill_and_udp,
    "set": "gym",
}
