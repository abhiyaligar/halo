"""Gym train fault: mid_g242_cache_dir_and_scale_zero."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, kubectl
from faults.utils.constants import DEPLOYMENT, NAMESPACE

def inject_mid_g242_cache_dir_and_scale_zero() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "nginx-cache", "emptyDir": {"medium": "Memory", "sizeLimit": "1Ki"}},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/volumeMounts/-",
                "value": {"name": "nginx-cache", "mountPath": "/var/cache/nginx"},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "nginx-run", "emptyDir": {"sizeLimit": "1Ki"}},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/volumeMounts/-",
                "value": {"name": "nginx-run", "mountPath": "/var/run"},
            }
        ]
    )
    kubectl("scale", "deployment", DEPLOYMENT, "-n", NAMESPACE, "--replicas=0", "--timeout=30s")

SCENARIO = {
    "id": "mid_g242_cache_dir_and_scale_zero",
    "difficulty": "mid",
    "summary": 'nginx cache emptyDir is 1Ki and kubectl scales replicas to 0',
    "inject": inject_mid_g242_cache_dir_and_scale_zero,
    "set": "gym",
}
