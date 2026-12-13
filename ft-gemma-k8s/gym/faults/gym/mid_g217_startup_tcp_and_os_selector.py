"""Gym train fault: mid_g217_startup_tcp_and_os_selector."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, patch_deployment

def inject_mid_g217_startup_tcp_and_os_selector() -> None:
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
                "schedulerName": "halo-missing-scheduler",
                "nodeSelector": {"kubernetes.io/os": "windows", "kubernetes.io/arch": "s390x"},
                "containers": [{"name": "web"}]
            }}}
        }
    )

SCENARIO = {
    "id": "mid_g217_startup_tcp_and_os_selector",
    "difficulty": "mid",
    "summary": 'startup TCP probe hits port 9 and the scheduler/nodeSelector cannot place the pod',
    "inject": inject_mid_g217_startup_tcp_and_os_selector,
    "set": "gym",
}
