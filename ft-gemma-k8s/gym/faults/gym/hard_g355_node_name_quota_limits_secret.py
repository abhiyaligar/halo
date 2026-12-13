"""Gym train fault: hard_g355_node_name_quota_limits_secret."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SECRET_APP

def inject_hard_g355_node_name_quota_limits_secret() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/nodeName",
                "value": "halo-no-such-worker",
            },
            {
                "op": "add",
                "path": "/spec/template/spec/tolerations",
                "value": [{"key": "halo", "operator": "Equal", "value": "block", "effect": "NoSchedule"}],
            }
        ]
    )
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
    kubectl("delete", "secret", SECRET_APP, "-n", NAMESPACE, "--wait=true", "--grace-period=0")
    patch_deployment({
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/secret-gone": "app-secret", "halo.fault/wave": "1"}}}}
    })

SCENARIO = {
    "id": "hard_g355_node_name_quota_limits_secret",
    "difficulty": "hard",
    "summary": 'fake nodeName, memory limit quota, and deleted secret',
    "inject": inject_hard_g355_node_name_quota_limits_secret,
    "set": "gym",
}
