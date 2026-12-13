"""Gym train fault: mid_g131_hostpath_file_replaces_conf."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g131_hostpath_file_replaces_conf() -> None:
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

SCENARIO = {
    "id": "mid_g131_hostpath_file_replaces_conf",
    "difficulty": "mid",
    "summary": 'hostPath file /etc/hostname is mounted over default.conf via subPath',
    "inject": inject_mid_g131_hostpath_file_replaces_conf,
    "set": "gym",
}
