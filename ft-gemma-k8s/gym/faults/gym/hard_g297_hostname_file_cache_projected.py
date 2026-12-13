"""Gym train fault: hard_g297_hostname_file_cache_projected."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_hard_g297_hostname_file_cache_projected() -> None:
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
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/volumes/2",
                "value": {
                    "name": "token",
                    "projected": {"sources": [
                        {"secret": {"name": "app-secret", "items": [{"key": "NO_SUCH_TOKEN", "path": "token"}]}},
                        {"configMap": {"name": "app-config", "items": [{"key": "WELCOME", "path": "welcome"}]}},
                    ]},
                },
            }
        ]
    )

SCENARIO = {
    "id": "hard_g297_hostname_file_cache_projected",
    "difficulty": "hard",
    "summary": 'hostname file replaces conf, 1Ki cache emptyDir, and projected key missing',
    "inject": inject_hard_g297_hostname_file_cache_projected,
    "set": "gym",
}
