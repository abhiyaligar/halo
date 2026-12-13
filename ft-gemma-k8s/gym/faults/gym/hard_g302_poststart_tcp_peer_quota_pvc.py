"""Gym train fault: hard_g302_poststart_tcp_peer_quota_pvc."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g302_poststart_tcp_peer_quota_pvc() -> None:
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/containers/0/lifecycle",
                "value": {"postStart": {"tcpSocket": {"port": 9}}},
            }
        ]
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
    raw = f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    persistentvolumeclaims: "0"
"""
    apply_yaml(raw)
    json_patch_deployment([
        {"op": "add", "path": "/spec/template/spec/volumes/-", "value": {
            "name": "blocked-data",
            "persistentVolumeClaim": {"claimName": "needs-a-pvc"},
        }},
        {"op": "add", "path": "/spec/template/spec/containers/0/volumeMounts/-", "value": {
            "name": "blocked-data", "mountPath": "/var/blocked",
        }},
    ])

SCENARIO = {
    "id": "hard_g302_poststart_tcp_peer_quota_pvc",
    "difficulty": "hard",
    "summary": 'postStart TCP hook, missing affinity peer, and PVC quota 0',
    "inject": inject_hard_g302_poststart_tcp_peer_quota_pvc,
    "set": "gym",
}
