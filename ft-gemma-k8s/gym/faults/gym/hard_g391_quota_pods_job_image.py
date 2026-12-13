"""Gym train fault: hard_g391_quota_pods_job_image."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g391_quota_pods_job_image() -> None:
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
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/image",
                "value": "nginx@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/imagePullPolicy",
                "value": "Always",
            }
        ]
    )

SCENARIO = {
    "id": "hard_g391_quota_pods_job_image",
    "difficulty": "hard",
    "summary": 'pod quota is 1, a Job holds it, and the web image digest will not pull',
    "inject": inject_hard_g391_quota_pods_job_image,
    "set": "gym",
}
