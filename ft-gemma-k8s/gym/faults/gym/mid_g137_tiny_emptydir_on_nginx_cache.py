"""Gym train fault: mid_g137_tiny_emptydir_on_nginx_cache."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g137_tiny_emptydir_on_nginx_cache() -> None:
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

SCENARIO = {
    "id": "mid_g137_tiny_emptydir_on_nginx_cache",
    "difficulty": "mid",
    "summary": '1Ki emptyDirs replace /var/cache/nginx and /var/run',
    "inject": inject_mid_g137_tiny_emptydir_on_nginx_cache,
    "set": "gym",
}
