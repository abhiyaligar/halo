"""Gym train fault: hard_g317_quota_limits_mem_hugepage_secret."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SECRET_APP

def inject_hard_g317_quota_limits_mem_hugepage_secret() -> None:
    name = "prod-quota"
    apply_yaml(f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: {name}
  namespace: {NAMESPACE}
  labels:
    halo.fault/kind: memory-ceiling
spec:
  hard:
    limits.memory: 64Mi
    requests.memory: 64Mi
""")
    patch_deployment({"spec": {"template": {"metadata": {"labels": {"halo.fault/quota": "limits-mem"}}}}})
    json_patch_deployment(
        [
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/0/resources",
                "value": {
                    "requests": {"cpu": "50m", "memory": "64Mi", "hugepages-2Mi": "64Mi"},
                    "limits": {"cpu": "200m", "memory": "128Mi", "hugepages-2Mi": "64Mi"},
                },
            }
        ]
    )
    kubectl("delete", "secret", SECRET_APP, "-n", NAMESPACE, "--wait=true", "--grace-period=0")
    patch_deployment({
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/secret-gone": "app-secret", "halo.fault/wave": "1"}}}}
    })

SCENARIO = {
    "id": "hard_g317_quota_limits_mem_hugepage_secret",
    "difficulty": "hard",
    "summary": 'memory limit quota, hugepages request, and deleted secret',
    "inject": inject_hard_g317_quota_limits_mem_hugepage_secret,
    "set": "gym",
}
