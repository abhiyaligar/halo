"""Gym train fault: hard_g261_holder_node_scheduler."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g261_holder_node_scheduler() -> None:
    patch_deployment({"spec": {"replicas": 0}}, recreate=False)
    kubectl(
        "wait", "--for=delete", "pod", "-l", "app=web-api",
        "-n", NAMESPACE, "--timeout=120s", check=False,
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
    requests.cpu: "2"
    requests.memory: 2Gi
    limits.cpu: "4"
    limits.memory: 4Gi
""")
    apply_yaml(f"""
apiVersion: v1
kind: Pod
metadata:
  name: quota-holder
  namespace: {NAMESPACE}
spec:
  restartPolicy: Never
  containers:
    - name: hold
      image: nginx:1.25-alpine
      command: ["sleep", "3600"]
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
        limits:
          cpu: 50m
          memory: 32Mi
""")
    patch_deployment(
        {
            "spec": {
                "replicas": 1,
                "template": {
                    "spec": {
                        "schedulerName": "halo-missing-scheduler",
                        "containers": [{"name": "web"}],
                    }
                },
            }
        },
        recreate=False,
    )

SCENARIO = {
    "id": "hard_g261_holder_node_scheduler",
    "difficulty": "hard",
    "summary": "Holder fills pods=1 after scale-wait; web returns with missing schedulerName",
    "inject": inject_hard_g261_holder_node_scheduler,
    "set": "gym",
}
