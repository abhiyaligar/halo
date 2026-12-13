"""Gym train fault: hard_g345_tcp_startup_seccomp_csi."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_hard_g345_tcp_startup_seccomp_csi() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/startupProbe",
                "value": {"tcpSocket": {"port": 9}, "failureThreshold": 2, "periodSeconds": 1, "timeoutSeconds": 1},
            }
        ]
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {
                    "seccompProfile": {"type": "Localhost", "localhostProfile": "profiles/halo-missing.json"}
                },
                "containers": [{"name": "web"}]
            }}}
        }
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "csi-missing", "csi": {"driver": "halo.missing.csi", "volumeAttributes": {"id": "none"}}},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/volumeMounts/-",
                "value": {"name": "csi-missing", "mountPath": "/mnt/csi", "readOnly": True},
            }
        ]
    )

SCENARIO = {
    "id": "hard_g345_tcp_startup_seccomp_csi",
    "difficulty": "hard",
    "summary": 'startup TCP port 9, missing seccomp profile, and missing CSI driver',
    "inject": inject_hard_g345_tcp_startup_seccomp_csi,
    "set": "gym",
}
