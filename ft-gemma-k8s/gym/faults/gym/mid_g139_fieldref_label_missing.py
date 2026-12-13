"""Gym train fault: mid_g139_fieldref_label_missing."""
from __future__ import annotations

from faults.utils.k8s import json_patch_deployment

def inject_mid_g139_fieldref_label_missing() -> None:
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

SCENARIO = {
    "id": "mid_g139_fieldref_label_missing",
    "difficulty": "mid",
    "summary": 'env POD_TRACK fieldRef reads label halo.dev/track, which the pod lacks',
    "inject": inject_mid_g139_fieldref_label_missing,
    "set": "gym",
}
