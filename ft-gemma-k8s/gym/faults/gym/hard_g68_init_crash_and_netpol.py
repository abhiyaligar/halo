"""Gym train fault: hard_g68_init_crash_and_netpol."""
from __future__ import annotations
from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE, DEPLOYMENT

def inject_hard_g68_init_crash_and_netpol() -> None:
    apply_yaml(f"""
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-ingress-g18
  namespace: {NAMESPACE}
spec:
  podSelector:
    matchLabels:
      app: {DEPLOYMENT}
  policyTypes: ["Ingress"]
  ingress: []
""")
    patch_deployment({
        "spec": {"template": {"spec": {"initContainers": [{
            "name": "bootstrap",
            "command": ["sh", "-c", "exit 1"]
        }]}}}
    })

SCENARIO = {
    "id": "hard_g68_init_crash_and_netpol",
    "difficulty": "hard",
    "summary": 'Init exit 1 + ingress NetworkPolicy deny',
    "inject": inject_hard_g68_init_crash_and_netpol,
    "set": "gym"
}
