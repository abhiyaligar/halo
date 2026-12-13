"""Gym train fault: hard_g288_pdb_bad_image_quota_pods."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import DEPLOYMENT, NAMESPACE

def inject_hard_g288_pdb_bad_image_quota_pods() -> None:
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
    manifest = "\n".join([
        "apiVersion: v1",
        "kind: ResourceQuota",
        "metadata:",
        "  name: prod-quota",
        f"  namespace: {NAMESPACE}",
        "spec:",
        "  hard:",
        '    pods: "0"',
    ])
    apply_yaml(manifest)
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/quota": "pods-0"}}}}})
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "image": "nginx:1.25-alpine-not-present-locally",
                    "imagePullPolicy": "Never"
                }]
            }}}
        }
    )

SCENARIO = {
    "id": "hard_g288_pdb_bad_image_quota_pods",
    "difficulty": "hard",
    "summary": 'PDB maxUnavailable 0 stalls a missing-image roll while pod quota is also 0',
    "inject": inject_hard_g288_pdb_bad_image_quota_pods,
    "set": "gym",
}
