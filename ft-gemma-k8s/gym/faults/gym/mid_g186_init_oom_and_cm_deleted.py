"""Gym train fault: mid_g186_init_oom_and_cm_deleted."""
from __future__ import annotations

from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_mid_g186_init_oom_and_cm_deleted() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "initContainers": [{
                    "name": "bootstrap",
                    "command": ["sh", "-c", "blob=x; while true; do blob=$blob$blob; done"],
                    "resources": {
                        "requests": {"cpu": "10m", "memory": "8Mi"},
                        "limits": {"cpu": "50m", "memory": "8Mi"}
                    }
                }]
            }}}
        }
    )
    kubectl("delete", "configmap", CONFIGMAP_NGINX, "-n", NAMESPACE, "--wait=true")
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/cm-gone": "nginx"}}}}})

SCENARIO = {
    "id": "mid_g186_init_oom_and_cm_deleted",
    "difficulty": "mid",
    "summary": 'init OOMs and nginx-config is deleted before the rollout',
    "inject": inject_mid_g186_init_oom_and_cm_deleted,
    "set": "gym",
}
