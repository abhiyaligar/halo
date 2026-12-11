"""Gym train fault: hard_g99_label_and_netpol_mismatch."""
from __future__ import annotations

from faults.utils.constants import DEPLOYMENT, NAMESPACE, NODE_PORT, SERVICE
from faults.utils.k8s import apply_yaml, patch_service
from faults.utils.nginx import replace_nginx_conf


def inject_hard_g99_label_and_netpol_mismatch() -> None:
    apply_yaml(
        f"""
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-tier-frontend-only
  namespace: {NAMESPACE}
spec:
  podSelector:
    matchLabels:
      app: {DEPLOYMENT}
  policyTypes: ["Ingress"]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              tier: frontend
"""
    )
    # Reliable break on flannel: health passes but / returns 500 (shallow readiness).
    replace_nginx_conf(listen=80, root_ok=False, restart=True)
    patch_service(
        SERVICE,
        {
            "spec": {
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
    "id": "hard_g99_label_and_netpol_mismatch",
    "difficulty": "hard",
    "summary": "NetworkPolicy allow only tier=frontend plus nginx / returns 500",
    "inject": inject_hard_g99_label_and_netpol_mismatch,
    "set": "gym"
}
