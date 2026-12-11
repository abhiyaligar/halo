"""Gym train fault: hard_g95_networkpolicy_ipblock_deny."""
from __future__ import annotations

from faults.utils.constants import DEPLOYMENT, NAMESPACE, NODE_PORT, SERVICE
from faults.utils.k8s import apply_yaml, patch_service


def inject_hard_g95_networkpolicy_ipblock_deny() -> None:
    # Valid ipBlock that matches nothing useful in-cluster, plus Service break for flannel.
    apply_yaml(
        f"""
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-via-ipblock
  namespace: {NAMESPACE}
spec:
  podSelector:
    matchLabels:
      app: {DEPLOYMENT}
  policyTypes: ["Ingress"]
  ingress:
    - from:
        - ipBlock:
            cidr: 198.51.100.0/24
"""
    )
    patch_service(
        SERVICE,
        {
            "spec": {
                "selector": {"app": "web-api", "net": "ipblock"},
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
    "id": "hard_g95_networkpolicy_ipblock_deny",
    "difficulty": "hard",
    "summary": "NetworkPolicy ipBlock allow-list plus Service selector empty endpoints",
    "inject": inject_hard_g95_networkpolicy_ipblock_deny,
    "set": "gym"
}
