"""Gym train fault: hard_g279_poststart_http_tcp_sidecar."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g279_poststart_http_tcp_sidecar() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "lifecycle": {
                        "postStart": {"httpGet": {"path": "/healthz", "port": 9, "scheme": "HTTP"}},
                        "preStop": {"exec": {"command": ["true"]}}
                    }
                }]
            }}}
        }
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/lifecycle",
                "value": {"postStart": {"tcpSocket": {"port": 9}}},
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/1/lifecycle",
                "value": {
                    "postStart": {"exec": {"command": ["sh", "-c", "exit 7"]}},
                    "preStop": {"httpGet": {"path": "/", "port": 1, "scheme": "HTTP"}},
                },
            }
        ]
    )

SCENARIO = {
    "id": "hard_g279_poststart_http_tcp_sidecar",
    "difficulty": "hard",
    "summary": 'web postStart HTTP and TCP hooks fail and sidecar hooks fail too',
    "inject": inject_hard_g279_poststart_http_tcp_sidecar,
    "set": "gym",
}
