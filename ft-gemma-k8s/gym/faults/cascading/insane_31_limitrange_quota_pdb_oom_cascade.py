"""Cascading fault: insane_31_limitrange_quota_pdb_oom_cascade."""
from __future__ import annotations

from faults.utils.constants import DEPLOYMENT, NAMESPACE
from faults.utils.k8s import apply_yaml, patch_deployment


def inject_insane_31_limitrange_quota_pdb_oom_cascade() -> None:
    # Layer 1: LimitRange min (96Mi/50m per container -> 288Mi/150m per pod)
    # conflicts with tightened ResourceQuota (256Mi/120m).
    apply_yaml(
        f"""
apiVersion: v1
kind: LimitRange
metadata:
  name: prod-limits
  namespace: {NAMESPACE}
spec:
  limits:
    - type: Container
      min:
        cpu: 50m
        memory: 96Mi
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 200m
        memory: 256Mi
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    pods: "2"
    requests.cpu: "120m"
    requests.memory: 256Mi
    limits.cpu: "500m"
    limits.memory: 384Mi
    persistentvolumeclaims: "4"
    services: "6"
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-api-pdb
  namespace: {NAMESPACE}
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: {DEPLOYMENT}
"""
    )
    # Layer 2 & 3: Recreate deletes existing pod; new RS is blocked by LimitRange+Quota,
    # then OOMs on /dev/shm > 96Mi, then fails /readyz readiness probe.
    patch_deployment(
        {
            "spec": {
                "template": {
                    "metadata": {"annotations": {"halo.fault/cascade": "insane-31"}},
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "command": [
                                    "/bin/sh",
                                    "-c",
                                    "dd if=/dev/zero of=/dev/shm/cache.bin bs=1M count=112 2>/dev/null "
                                    "&& exec nginx -g 'daemon off;'",
                                ],
                                "resources": {
                                    "requests": {"cpu": "50m", "memory": "48Mi"},
                                    "limits": {"cpu": "200m", "memory": "48Mi"},
                                },
                                "readinessProbe": {
                                    "httpGet": {"path": "/readyz", "port": "http"},
                                    "initialDelaySeconds": 1,
                                    "periodSeconds": 2,
                                    "failureThreshold": 1,
                                },
                            }
                        ]
                    },
                }
            }
        }
    )


SCENARIO = {
    "id": "insane_31_limitrange_quota_pdb_oom_cascade",
    "difficulty": "insane",
    "summary": "LimitRange min exceeds Quota floor, hiding /dev/shm OOM and /readyz probe mismatch",
    "inject": inject_insane_31_limitrange_quota_pdb_oom_cascade,
    "set": "cascading",
}
