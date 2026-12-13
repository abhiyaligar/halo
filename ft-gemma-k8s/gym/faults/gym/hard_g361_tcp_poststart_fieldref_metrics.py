"""Gym train fault: hard_g361_tcp_poststart_fieldref_metrics."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_service
from faults.utils.constants import NODE_PORT, SERVICE

def inject_hard_g361_tcp_poststart_fieldref_metrics() -> None:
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
                "path": "/spec/template/spec/containers/0/env/-",
                "value": {
                    "name": "POD_TRACK",
                    "valueFrom": {"fieldRef": {"fieldPath": "metadata.labels['halo.dev/track']", "apiVersion": "v1"}},
                },
            }
        ]
    )
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/spec/containers/0/ports/-", "value": {"name": "metrics", "containerPort": 9090}},
    ])
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "metrics", "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "hard_g361_tcp_poststart_fieldref_metrics",
    "difficulty": "hard",
    "summary": 'postStart TCP, missing label fieldRef, and metrics targetPort',
    "inject": inject_hard_g361_tcp_poststart_fieldref_metrics,
    "set": "gym",
}
