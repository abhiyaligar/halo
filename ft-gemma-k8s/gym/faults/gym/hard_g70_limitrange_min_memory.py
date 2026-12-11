"""Gym train fault: hard_g70_limitrange_min_memory."""
from __future__ import annotations

from faults.utils.constants import NAMESPACE
from faults.utils.k8s import apply_yaml, patch_deployment


def inject_hard_g70_limitrange_min_memory() -> None:
    apply_yaml(
        f"""
apiVersion: v1
kind: LimitRange
metadata:
  name: mem-floor
  namespace: {NAMESPACE}
spec:
  limits:
    - type: Container
      min:
        memory: 256Mi
      max:
        memory: 512Mi
      default:
        memory: 256Mi
      defaultRequest:
        memory: 256Mi
"""
    )
    # Force Recreate onto an unschedulable nodeSelector so Ready cannot stay green
    # even if LimitRange mutates requests upward.
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "nodeSelector": {"halo.bench/limitrange": "blocked"},
                        "containers": [
                            {
                                "name": "web",
                                "resources": {
                                    "requests": {"cpu": "50m", "memory": "64Mi"},
                                    "limits": {"cpu": "200m", "memory": "128Mi"}
                                }
                            }
                        ]
                    }
                }
            }
        }
    )


SCENARIO = {
    "id": "hard_g70_limitrange_min_memory",
    "difficulty": "hard",
    "summary": "LimitRange min memory plus impossible nodeSelector after Recreate",
    "inject": inject_hard_g70_limitrange_min_memory,
    "set": "gym"
}
