"""Gym train fault: hard_g383_peer_affinity_holder_seccomp."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_hard_g383_peer_affinity_holder_seccomp() -> None:
    patch_deployment({
        "spec": {"template": {"spec": {
            "affinity": {"podAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": [{
                "labelSelector": {"matchLabels": {"halo.dev/colocated": "peer"}},
                "topologyKey": "kubernetes.io/hostname",
            }]}},
            "securityContext": {
                "seccompProfile": {
                    "type": "Localhost",
                    "localhostProfile": "profiles/halo-missing.json",
                }
            },
            "containers": [{"name": "web"}],
        }}}
    })

SCENARIO = {
    "id": "hard_g383_peer_affinity_holder_seccomp",
    "difficulty": "hard",
    "summary": "Required podAffinity to missing peer plus Localhost seccomp profile that does not exist",
    "inject": inject_hard_g383_peer_affinity_holder_seccomp,
    "set": "gym",
}
