"""Gym train fault: hard_g335_os_selector_notin_peer."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_hard_g335_os_selector_notin_peer() -> None:
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "schedulerName": "halo-missing-scheduler",
                "nodeSelector": {"kubernetes.io/os": "windows", "kubernetes.io/arch": "s390x"},
                "containers": [{"name": "web"}]
            }}}
        }
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "affinity": {"nodeAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": {
                    "nodeSelectorTerms": [{
                        "matchExpressions": [{
                            "key": "kubernetes.io/os",
                            "operator": "NotIn",
                            "values": ["linux"]
                        }],
                        "matchFields": [{
                            "key": "metadata.name",
                            "operator": "NotIn",
                            "values": ["kubelet-placeholder"]
                        }]
                    }]
                }}},
                "containers": [{"name": "web"}]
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

SCENARIO = {
    "id": "hard_g335_os_selector_notin_peer",
    "difficulty": "hard",
    "summary": 'windows selector, NotIn linux, and pod affinity to a missing peer',
    "inject": inject_hard_g335_os_selector_notin_peer,
    "set": "gym",
}
