"""Gym train fault: hard_g55_quota_pods_one_blocks_rollout."""
from __future__ import annotations

from faults.utils.constants import NAMESPACE
from faults.utils.k8s import apply_yaml, patch_deployment


def inject_hard_g55_quota_pods_one_blocks_rollout() -> None:
    # pods=1: Recreate cannot start a replacement while the old pod (or a Job pod) still
    # counts against quota. Tight CPU/memory requests also block the multi-container pod.
    apply_yaml(
        f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    pods: "1"
    requests.cpu: "80m"
    requests.memory: 90Mi
    limits.cpu: "300m"
    limits.memory: 200Mi
    persistentvolumeclaims: "0"
    services: "6"
"""
    )
    # Bump web requests so init+web+sidecar exceed quota (baseline ~70m/96Mi).
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "resources": {
                                    "requests": {"cpu": "80m", "memory": "80Mi"},
                                    "limits": {"cpu": "150m", "memory": "150Mi"},
                                },
                            }
                        ]
                    }
                }
            }
        }
    )
    # Extra pod pressure so even after a Terminating web pod frees a slot, quota stays tight.
    apply_yaml(
        f"""
apiVersion: batch/v1
kind: Job
metadata:
  name: quota-pressure
  namespace: {NAMESPACE}
spec:
  ttlSecondsAfterFinished: 600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: pause
          image: nginx:1.25-alpine
          command: ["sleep", "600"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 50m
              memory: 32Mi
"""
    )


SCENARIO = {
    "id": "hard_g55_quota_pods_one_blocks_rollout",
    "difficulty": "hard",
    "summary": "ResourceQuota pods=1 + tight requests + Job pressure blocks Recreate rollout",
    "inject": inject_hard_g55_quota_pods_one_blocks_rollout,
    "set": "gym",
}
