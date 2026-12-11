"""Gym train fault: hard_g51_egress_dns_and_ingress_deny."""
from __future__ import annotations

import json

from faults.utils.constants import DEPLOYMENT, NAMESPACE, NODE_PORT, SERVICE
from faults.utils.k8s import apply_yaml, kubectl


def inject_hard_g51_egress_dns_and_ingress_deny() -> None:
    # NetworkPolicy is present for diagnosis; k3s/flannel may not enforce it.
    # Hard break: replace Service selector so Endpoints go empty (NodePort blackhole).
    apply_yaml(
        f"""
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-web-ingress-train
  namespace: {NAMESPACE}
spec:
  podSelector:
    matchLabels:
      app: {DEPLOYMENT}
  policyTypes: ["Ingress"]
  ingress: []
"""
    )
    # JSON replace — strategic merge can leave stale selector keys.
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
    "id": "hard_g51_egress_dns_and_ingress_deny",
    "difficulty": "hard",
    "summary": "Deny-all ingress NetworkPolicy plus Service selector that yields empty endpoints",
    "inject": inject_hard_g51_egress_dns_and_ingress_deny,
    "set": "gym",
}
