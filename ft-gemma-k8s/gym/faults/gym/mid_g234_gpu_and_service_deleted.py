"""Gym train fault: mid_g234_gpu_and_service_deleted."""
from __future__ import annotations

from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SERVICE

def inject_mid_g234_gpu_and_service_deleted() -> None:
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
    kubectl("delete", "svc", SERVICE, "-n", NAMESPACE, "--wait=true", "--ignore-not-found=true")

SCENARIO = {
    "id": "mid_g234_gpu_and_service_deleted",
    "difficulty": "mid",
    "summary": 'a GPU is requested and the Service is deleted',
    "inject": inject_mid_g234_gpu_and_service_deleted,
    "set": "gym",
}
