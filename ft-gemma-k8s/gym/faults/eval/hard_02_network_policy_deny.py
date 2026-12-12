"""Eval fault: hard_02_network_policy_deny."""
from __future__ import annotations

import json

from faults.utils.constants import DEPLOYMENT, NAMESPACE, NODE_PORT, SERVICE
from faults.utils.k8s import apply_yaml, kubectl


def inject_hard_02_network_policy_deny() -> None:
    # NetworkPolicy is the diagnostic clue. k3s/flannel often does not enforce it,
    # so also empty Service endpoints so NodePort hosted-check fails (same pattern
    # as gym hard_g51).
    apply_yaml(
        f"""
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: {NAMESPACE}
spec:
  podSelector:
    matchLabels:
      app: {DEPLOYMENT}
  policyTypes:
    - Ingress
  ingress: []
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
                    "value": {"app": "web-api", "policy": "denied"},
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
    "id": "hard_02_network_policy_deny",
    "difficulty": "hard",
    "summary": "Deny-all ingress NetworkPolicy plus Service selector that yields empty endpoints",
    "inject": inject_hard_02_network_policy_deny,
    "set": "eval",
}
