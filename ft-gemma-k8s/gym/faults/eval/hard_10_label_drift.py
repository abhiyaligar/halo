"""Eval fault: hard_10_label_drift."""
from __future__ import annotations

import json

from faults.utils.constants import NAMESPACE, NODE_PORT, SERVICE
from faults.utils.k8s import kubectl


def inject_hard_10_label_drift() -> None:
    # Deployment matchLabels are immutable — cannot retarget pod template labels
    # away from the selector. Drift the Service instead so endpoints go empty while
    # pods stay Ready (same observable break as "labels no longer match the Service").
    kubectl(
        "patch",
        "svc",
        SERVICE,
        "-n",
        NAMESPACE,
        "--type",
        "json",
        "-p",
        json.dumps(
            [
                {
                    "op": "replace",
                    "path": "/spec/selector",
                    "value": {"app": "web-api-v2", "tier": "api"},
                },
                {
                    "op": "replace",
                    "path": "/spec/ports",
                    "value": [
                        {
                            "name": "http",
                            "port": 80,
                            "targetPort": "http",
                            "nodePort": NODE_PORT,
                        }
                    ],
                },
            ]
        ),
    )


SCENARIO = {
    "id": "hard_10_label_drift",
    "difficulty": "hard",
    "summary": "Service selector expects web-api-v2; pods still labeled web-api",
    "inject": inject_hard_10_label_drift,
    "set": "eval",
}
