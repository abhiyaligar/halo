"""Gym train fault: mid_g120_seccomp_localhost_profile_missing."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g120_seccomp_localhost_profile_missing() -> None:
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
    "id": "mid_g120_seccomp_localhost_profile_missing",
    "difficulty": "mid",
    "summary": 'seccomp localhost profile profiles/halo-missing.json does not exist',
    "inject": inject_mid_g120_seccomp_localhost_profile_missing,
    "set": "gym",
}
