"""Gym train fault: mid_g241_welcome_as_conf_and_pdb."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import DEPLOYMENT, NAMESPACE

def inject_mid_g241_welcome_as_conf_and_pdb() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/volumes/0",
                "value": {
                    "name": "nginx-conf",
                    "configMap": {
                        "name": "app-config",
                        "items": [{"key": "WELCOME", "path": "default.conf"}],
                    },
                },
            }
        ]
    )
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

SCENARIO = {
    "id": "mid_g241_welcome_as_conf_and_pdb",
    "difficulty": "mid",
    "summary": 'WELCOME is mounted as default.conf and a PDB stalls a bad-image rollout',
    "inject": inject_mid_g241_welcome_as_conf_and_pdb,
    "set": "gym",
}
