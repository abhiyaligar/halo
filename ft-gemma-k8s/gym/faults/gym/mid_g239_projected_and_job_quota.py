"""Gym train fault: mid_g239_projected_and_job_quota."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g239_projected_and_job_quota() -> None:
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/volumes/2",
                "value": {
                    "name": "token",
                    "projected": {"sources": [
                        {"secret": {"name": "app-secret", "items": [{"key": "NO_SUCH_TOKEN", "path": "token"}]}},
                        {"configMap": {"name": "app-config", "items": [{"key": "WELCOME", "path": "welcome"}]}},
                    ]},
                },
            }
        ]
    )
    apply_yaml(f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    pods: "1"
""")
    apply_yaml(f"""
apiVersion: batch/v1
kind: Job
metadata:
  name: quota-anchor
  namespace: {NAMESPACE}
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: hold
          image: nginx:1.25-alpine
          command: ["sleep", "600"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 50m
              memory: 32Mi
""")
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/quota": "job-holds-slot"}}}}})

SCENARIO = {
    "id": "mid_g239_projected_and_job_quota",
    "difficulty": "mid",
    "summary": 'projected secret key is missing and a Job holds the only pod slot',
    "inject": inject_mid_g239_projected_and_job_quota,
    "set": "gym",
}
