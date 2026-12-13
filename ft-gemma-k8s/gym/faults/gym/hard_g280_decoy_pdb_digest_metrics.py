"""Gym train fault: hard_g280_decoy_pdb_digest_metrics."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment, patch_service
from faults.utils.constants import DEPLOYMENT, NAMESPACE, NODE_PORT, SERVICE

def inject_hard_g280_decoy_pdb_digest_metrics() -> None:
    apply_yaml(f"""
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: decoy-deny-ingress
  namespace: {NAMESPACE}
spec:
  podSelector:
    matchLabels:
      app: {DEPLOYMENT}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress:
    - ports:
        - protocol: UDP
          port: 53
""")
    apply_yaml(f"""
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: {NAMESPACE}
spec:
  maxUnavailable: 0
  selector:
    matchLabels:
      app: {DEPLOYMENT}
  unhealthyPodEvictionPolicy: AlwaysAllow
""")
    patch_deployment({
        "spec": {
            "strategy": {"type": "RollingUpdate", "rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1}},
            "template": {"spec": {"containers": [{
                "name": "web",
                "image": "nginx:pdb-wave-missing",
                "imagePullPolicy": "Always",
            }]}},
        }
    }, recreate=False)
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/spec/containers/0/ports/-", "value": {"name": "metrics", "containerPort": 9090}},
    ])
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "metrics", "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "hard_g280_decoy_pdb_digest_metrics",
    "difficulty": "hard",
    "summary": 'NetworkPolicy decoy, PDB-stalled bad digest, and metrics targetPort',
    "inject": inject_hard_g280_decoy_pdb_digest_metrics,
    "set": "gym",
}
