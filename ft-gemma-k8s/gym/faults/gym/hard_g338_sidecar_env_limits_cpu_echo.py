"""Gym train fault: hard_g338_sidecar_env_limits_cpu_echo."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g338_sidecar_env_limits_cpu_echo() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "sidecar",
                    "envFrom": [{"secretRef": {"name": "sidecar-secrets", "optional": False}}],
                    "env": [{"name": "SIDECAR_MODE", "value": "required"}]
                }]
            }}}
        }
    )
    apply_yaml(f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    limits.cpu: "100m"
    requests.cpu: "100m"
""")
    json_patch_deployment([
        {"op": "replace", "path": "/spec/template/metadata/annotations", "value": {"halo.fault/quota": "limits-cpu"}},
    ])
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/command",
                "value": ["echo", "halo"],
            }
        ]
    )

SCENARIO = {
    "id": "hard_g338_sidecar_env_limits_cpu_echo",
    "difficulty": "hard",
    "summary": 'sidecar secret missing, CPU limit quota, and web command echo',
    "inject": inject_hard_g338_sidecar_env_limits_cpu_echo,
    "set": "gym",
}
