"""Gym train fault: hard_g255_limits_mem_sidecar_bomb_secret."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SECRET_APP

def inject_hard_g255_limits_mem_sidecar_bomb_secret() -> None:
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
                "path": "/spec/template/spec/containers/1/command",
                "value": ["sh", "-c", "blob=z; while true; do blob=$blob$blob; done"],
            },
            {
                "op": "replace",
                "path": "/spec/template/spec/containers/1/resources",
                "value": {
                    "requests": {"cpu": "10m", "memory": "8Mi"},
                    "limits": {"cpu": "50m", "memory": "8Mi"},
                },
            }
        ]
    )
    kubectl("delete", "secret", SECRET_APP, "-n", NAMESPACE, "--wait=true", "--grace-period=0")
    patch_deployment({
        "spec": {"template": {"metadata": {"annotations": {"halo.fault/secret-gone": "app-secret", "halo.fault/wave": "1"}}}}
    })

SCENARIO = {
    "id": "hard_g255_limits_mem_sidecar_bomb_secret",
    "difficulty": "hard",
    "summary": 'memory limit quota is 64Mi, sidecar allocates to OOM, and app-secret is gone',
    "inject": inject_hard_g255_limits_mem_sidecar_bomb_secret,
    "set": "gym",
}
