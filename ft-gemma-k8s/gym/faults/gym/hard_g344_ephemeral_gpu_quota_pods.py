"""Gym train fault: hard_g344_ephemeral_gpu_quota_pods."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g344_ephemeral_gpu_quota_pods() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "sidecar",
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "16Mi", "ephemeral-storage": "10Ti"},
                        "limits": {"cpu": "50m", "memory": "32Mi", "ephemeral-storage": "10Ti"}
                    }
                }]
            }}}
        }
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "resources": {
                        "requests": {"cpu": "50m", "memory": "64Mi", "nvidia.com/gpu": "1"},
                        "limits": {"cpu": "200m", "memory": "128Mi", "nvidia.com/gpu": "1"}
                    }
                }]
            }}}
        }
    )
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

SCENARIO = {
    "id": "hard_g344_ephemeral_gpu_quota_pods",
    "difficulty": "hard",
    "summary": '10Ti ephemeral, GPU, and pods quota 0',
    "inject": inject_hard_g344_ephemeral_gpu_quota_pods,
    "set": "gym",
}
