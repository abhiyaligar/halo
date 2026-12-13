"""Gym train fault: mid_g127_pod_affinity_missing_peer."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_mid_g127_pod_affinity_missing_peer() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "affinity": {"podAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": [{
                    "labelSelector": {"matchLabels": {"halo.dev/colocated": "peer"}},
                    "topologyKey": "topology.kubernetes.io/zone",
                    "namespaceSelector": {}
                }]}},
                "containers": [{"name": "web"}]
            }}}
        }
    )

SCENARIO = {
    "id": "mid_g127_pod_affinity_missing_peer",
    "difficulty": "mid",
    "summary": 'required podAffinity wants a halo.dev/colocated peer that is not in the namespace',
    "inject": inject_mid_g127_pod_affinity_missing_peer,
    "set": "gym",
}
