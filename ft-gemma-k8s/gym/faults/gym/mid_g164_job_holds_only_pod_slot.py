"""Gym train fault: mid_g164_job_holds_only_pod_slot."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g164_job_holds_only_pod_slot() -> None:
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
    "id": "mid_g164_job_holds_only_pod_slot",
    "difficulty": "mid",
    "summary": 'a sleep Job occupies the only pod slot allowed by quota',
    "inject": inject_mid_g164_job_holds_only_pod_slot,
    "set": "gym",
}
