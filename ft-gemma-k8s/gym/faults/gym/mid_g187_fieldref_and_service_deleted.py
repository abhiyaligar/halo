"""Gym train fault: mid_g187_fieldref_and_service_deleted."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment, kubectl
from faults.utils.constants import NAMESPACE, SERVICE

def inject_mid_g187_fieldref_and_service_deleted() -> None:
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
    kubectl("delete", "svc", SERVICE, "-n", NAMESPACE, "--wait=true", "--ignore-not-found=true")

SCENARIO = {
    "id": "mid_g187_fieldref_and_service_deleted",
    "difficulty": "mid",
    "summary": 'a missing label fieldRef blocks startup and the Service is deleted',
    "inject": inject_mid_g187_fieldref_and_service_deleted,
    "set": "gym",
}
