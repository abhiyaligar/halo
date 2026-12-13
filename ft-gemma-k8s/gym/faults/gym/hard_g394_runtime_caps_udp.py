"""Gym train fault: hard_g394_runtime_caps_udp."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment, patch_service
from faults.utils.constants import NODE_PORT, SERVICE

def inject_hard_g394_runtime_caps_udp() -> None:
    json_patch_deployment(
        [
            {"op": "add", "path": "/spec/template/spec/runtimeClassName", "value": "halo-missing-runtime"},
            {"op": "add", "path": "/spec/template/spec/priorityClassName", "value": "halo-missing-priority"}
        ]
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {"runAsUser": 101, "runAsGroup": 101, "fsGroup": 101},
                "containers": [{
                    "name": "web",
                    "securityContext": {
                        "runAsUser": 101,
                        "allowPrivilegeEscalation": False,
                        "capabilities": {"drop": ["ALL"]}
                    }
                }]
            }}}
        }
    )
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "http", "nodePort": NODE_PORT, "protocol": "UDP"
    }]}})

SCENARIO = {
    "id": "hard_g394_runtime_caps_udp",
    "difficulty": "hard",
    "summary": 'missing RuntimeClass, dropped caps, and UDP Service',
    "inject": inject_hard_g394_runtime_caps_udp,
    "set": "gym",
}
