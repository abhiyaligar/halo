"""Gym train fault: hard_g260_job_slot_affinity_spread."""
from __future__ import annotations

from faults.utils.k8s import apply_yaml, json_patch_deployment, patch_deployment
from faults.utils.constants import NAMESPACE

def inject_hard_g260_job_slot_affinity_spread() -> None:
    apply_yaml(f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    pods: "1"
""")
    apply_yaml(f"""
apiVersion: batch/v1
kind: Job
metadata:
  name: quota-anchor
  namespace: {NAMESPACE}
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: hold
          image: nginx:1.25-alpine
          command: ["sleep", "600"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 50m
              memory: 32Mi
""")
    patch_deployment({"spec": {"template": {"metadata": {"annotations": {"halo.fault/quota": "job-holds-slot"}}}}})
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
    json_patch_deployment(
        [
            {
                "op": "add",
                "path": "/spec/template/spec/topologySpreadConstraints",
                "value": [{
                    "maxSkew": 1,
                    "minDomains": 8,
                    "topologyKey": "halo.dev/rack",
                    "whenUnsatisfiable": "DoNotSchedule",
                    "labelSelector": {"matchLabels": {"app": "web-api"}},
                    "matchLabelKeys": ["pod-template-hash"],
                }],
            }
        ]
    )

SCENARIO = {
    "id": "hard_g260_job_slot_affinity_spread",
    "difficulty": "hard",
    "summary": 'a Job holds the only pod slot while affinity and rack spread also cannot schedule',
    "inject": inject_hard_g260_job_slot_affinity_spread,
    "set": "gym",
}
