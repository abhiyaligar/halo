"""Gym train fault: hard_g76_two_netpols_deny."""
from __future__ import annotations

from faults.utils.constants import DEPLOYMENT, NAMESPACE, NODE_PORT, SERVICE
from faults.utils.k8s import apply_yaml, patch_service


def inject_hard_g76_two_netpols_deny() -> None:
    apply_yaml(
        f"""
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-a
  namespace: {NAMESPACE}
spec:
  podSelector:
    matchLabels:
      app: {DEPLOYMENT}
  policyTypes: ["Ingress"]
  ingress: []
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-b
  namespace: {NAMESPACE}
spec:
  podSelector:
    matchLabels:
      tier: api
  policyTypes: ["Ingress"]
  ingress: []
"""
    )
    patch_service(
        SERVICE,
        {
            "spec": {
                "selector": {"app": "ghost"},
                "ports": [
                    {
                        "name": "http",
                        "port": 80,
                        "targetPort": "http",
                        "nodePort": NODE_PORT
                    }
                ]
            }
        },
    )


SCENARIO = {
    "id": "hard_g76_two_netpols_deny",
    "difficulty": "hard",
    "summary": "Two deny NetworkPolicies plus Service selector with no endpoints",
    "inject": inject_hard_g76_two_netpols_deny,
    "set": "gym"
}
