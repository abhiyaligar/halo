"""Eval fault: hard_02_network_policy_deny."""
from __future__ import annotations
from faults.utils.k8s import apply_yaml
from faults.utils.constants import NAMESPACE, DEPLOYMENT

def inject_hard_02_network_policy_deny() -> None:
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

SCENARIO = {
    "id": "hard_02_network_policy_deny",
    "difficulty": "hard",
    "summary": "NetworkPolicy denies all ingress to web-api pods",
    "inject": inject_hard_02_network_policy_deny,
    "set": "eval",
}

