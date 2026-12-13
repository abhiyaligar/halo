"""Gym train fault: mid_g165_bare_pod_holds_quota_slot."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_mid_g165_bare_pod_holds_quota_slot() -> None:
    # Scale away, wait until no pods remain, then holder takes the only pods=1 slot.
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
                        "containers": [{
                            "name": "web",
                            "image": "nginx:quota-slot-missing",
                            "imagePullPolicy": "Always",
                        }]
                    }
                },
            }
        },
        recreate=False,
    )

SCENARIO = {
    "id": "mid_g165_bare_pod_holds_quota_slot",
    "difficulty": "mid",
    "summary": "After scale-to-0 wait, pods=1 holder blocks web return with bad image",
    "inject": inject_mid_g165_bare_pod_holds_quota_slot,
    "set": "gym",
}
