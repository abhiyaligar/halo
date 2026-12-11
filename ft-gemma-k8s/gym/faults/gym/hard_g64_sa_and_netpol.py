"""Gym train fault: hard_g64_sa_and_netpol."""
from __future__ import annotations
from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE, DEPLOYMENT

def inject_hard_g64_sa_and_netpol() -> None:
    apply_yaml(f"""
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress-g14
  namespace: {NAMESPACE}
spec:
  podSelector:
    matchLabels:
      app: {DEPLOYMENT}
  policyTypes: ["Ingress"]
  ingress: []
""")
    patch_deployment({
        "spec": {"template": {"spec": {
            "serviceAccountName": "missing-web-sa",
            "containers": [{"name": "web"}]
        }}}
    })

SCENARIO = {
    "id": "hard_g64_sa_and_netpol",
    "difficulty": "hard",
    "summary": 'Missing SA + deny-all ingress NetworkPolicy',
    "inject": inject_hard_g64_sa_and_netpol,
    "set": "gym"
}
