"""Gym train fault: hard_g52_netpol_namespace_selector_trap."""
from __future__ import annotations

import json

from faults.utils.constants import DEPLOYMENT, NAMESPACE, NODE_PORT, SERVICE
from faults.utils.k8s import apply_yaml, kubectl


def inject_hard_g52_netpol_namespace_selector_trap() -> None:
    apply_yaml(
        f"""
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-only-monitoring
  namespace: {NAMESPACE}
spec:
  podSelector:
    matchLabels:
      app: {DEPLOYMENT}
  policyTypes: ["Ingress"]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
"""
    )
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
                    "value": {"app": "web-api", "access": "monitoring-only"},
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
    "id": "hard_g52_netpol_namespace_selector_trap",
    "difficulty": "hard",
    "summary": "NetworkPolicy allow-list from monitoring ns + Service selector empty endpoints",
    "inject": inject_hard_g52_netpol_namespace_selector_trap,
    "set": "gym",
}
