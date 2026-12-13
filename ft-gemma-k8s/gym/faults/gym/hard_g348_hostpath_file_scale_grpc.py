"""Gym train fault: hard_g348_hostpath_file_scale_grpc."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, kubectl
from faults.utils.constants import DEPLOYMENT, NAMESPACE

def inject_hard_g348_hostpath_file_scale_grpc() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "hostname-file", "hostPath": {"path": "/etc/hostname", "type": "File"}},
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/volumeMounts/0",
                "value": {"name": "hostname-file", "mountPath": "/etc/nginx/conf.d/default.conf", "subPath": "hostname"},
            }
        ]
    )
    kubectl("scale", "deployment", DEPLOYMENT, "-n", NAMESPACE, "--replicas=0", "--timeout=30s")
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/readinessProbe",
                "value": {
                    "grpc": {"port": 80},
                    "periodSeconds": 2,
                    "failureThreshold": 1,
                    "timeoutSeconds": 1,
                },
            }
        ]
    )

SCENARIO = {
    "id": "hard_g348_hostpath_file_scale_grpc",
    "difficulty": "hard",
    "summary": 'hostname file over conf, scale to 0, and gRPC readiness',
    "inject": inject_hard_g348_hostpath_file_scale_grpc,
    "set": "gym",
}
