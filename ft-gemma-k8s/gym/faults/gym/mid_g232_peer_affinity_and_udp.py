"""Gym train fault: mid_g232_peer_affinity_and_udp."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment, patch_service
from faults.utils.constants import NODE_PORT, SERVICE

def inject_mid_g232_peer_affinity_and_udp() -> None:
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
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "http", "nodePort": NODE_PORT, "protocol": "UDP"
    }]}})

SCENARIO = {
    "id": "mid_g232_peer_affinity_and_udp",
    "difficulty": "mid",
    "summary": 'required pod affinity has no peer and the Service is UDP',
    "inject": inject_mid_g232_peer_affinity_and_udp,
    "set": "gym",
}
