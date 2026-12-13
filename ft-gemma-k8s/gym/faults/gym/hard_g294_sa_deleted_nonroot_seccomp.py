"""Gym train fault: hard_g294_sa_deleted_nonroot_seccomp."""
from __future__ import annotations

from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import NAMESPACE, SERVICE_ACCOUNT

def inject_hard_g294_sa_deleted_nonroot_seccomp() -> None:
    kubectl("delete", "serviceaccount", SERVICE_ACCOUNT, "-n", NAMESPACE, "--wait=true")
    patch_deployment({
        "spec": {"template": {"spec": {
            "automountServiceAccountToken": True,
            "containers": [{"name": "web"}],
        }}}
    })
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {"runAsNonRoot": True},
                "containers": [{"name": "web", "securityContext": {"runAsNonRoot": True, "allowPrivilegeEscalation": False}}]
            }}}
        }
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "securityContext": {
                    "seccompProfile": {"type": "Localhost", "localhostProfile": "profiles/halo-missing.json"}
                },
                "containers": [{"name": "web"}]
            }}}
        }
    )

SCENARIO = {
    "id": "hard_g294_sa_deleted_nonroot_seccomp",
    "difficulty": "hard",
    "summary": 'ServiceAccount is gone, runAsNonRoot is set, and seccomp profile is missing',
    "inject": inject_hard_g294_sa_deleted_nonroot_seccomp,
    "set": "gym",
}
