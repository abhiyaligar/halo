"""Gym train fault: hard_g358_pvc_startup_exec_min_cpu."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g358_pvc_startup_exec_min_cpu() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/volumes/-",
                "value": {"name": "data", "persistentVolumeClaim": {"claimName": "web-data-missing", "readOnly": False}},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/volumeMounts/-",
                "value": {"name": "data", "mountPath": "/data"},
            },
            {
                "op": "add",
                "path": "/spec/template/spec/initContainers/0/volumeMounts/-",
                "value": {"name": "data", "mountPath": "/data"},
            }
        ]
    )
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/startupProbe",
                "value": {
                    "exec": {"command": ["test", "-f", "/tmp/halo-booted"]},
                    "failureThreshold": 4,
                    "periodSeconds": 1,
                    "timeoutSeconds": 1,
                    "initialDelaySeconds": 0,
                },
            }
        ]
    )
    doc = [
        "apiVersion: v1",
        "kind: LimitRange",
        "metadata:",
        "  name: cpu-floor",
        f"  namespace: {NAMESPACE}",
        "spec:",
        "  limits:",
        "    - type: Container",
        "      min:",
        '        cpu: "2"',
        "        memory: 16Mi",
    ]
    apply_yaml("\n".join(doc))
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/limitrange": "min-cpu"}}}}})

SCENARIO = {
    "id": "hard_g358_pvc_startup_exec_min_cpu",
    "difficulty": "hard",
    "summary": 'missing PVC, startup file probe, and LimitRange min cpu',
    "inject": inject_hard_g358_pvc_startup_exec_min_cpu,
    "set": "gym",
}
