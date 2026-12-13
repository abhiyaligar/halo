"""Gym train fault: hard_g368_quit_peer_affinity_cm."""
from __future__ import annotations

from faults.utils.k8s import kubectl, patch_deployment
from faults.utils.constants import CONFIGMAP_NGINX, NAMESPACE

def inject_hard_g368_quit_peer_affinity_cm() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "args": ["-s", "quit"],
                    "workingDir": "/etc/nginx"
                }]
            }}}
        }
    )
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
    kubectl("delete", "configmap", CONFIGMAP_NGINX, "-n", NAMESPACE, "--wait=true")
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/cm-gone": "nginx"}}}}})

SCENARIO = {
    "id": "hard_g368_quit_peer_affinity_cm",
    "difficulty": "hard",
    "summary": 'nginx -s quit, missing affinity peer, and nginx-config deleted',
    "inject": inject_hard_g368_quit_peer_affinity_cm,
    "set": "gym",
}
