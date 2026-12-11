"""Eval fault: insane_05_cascading_quota_oom_probe."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment, apply_yaml
from faults.utils.constants import NAMESPACE, BUSYBOX

def inject_insane_05_cascading_quota_oom_probe() -> None:
    apply_yaml(
        f"""
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: {NAMESPACE}
spec:
  hard:
    pods: "3"
    requests.cpu: "120m"
    requests.memory: 160Mi
    limits.cpu: "400m"
    limits.memory: 220Mi
    persistentvolumeclaims: "4"
    services: "6"
"""
    )
    patch_deployment(
        {
            "spec": {
                "template": {
                    "metadata": {"annotations": {"halo.fault/cascade": "1"}},
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "command": [
                                    "/bin/sh",
                                    "-c",
                                    "dd if=/dev/zero of=/dev/shm/blob bs=1M count=64 || true; "
                                    "nginx -g 'daemon off;'",
                                ],
                                "resources": {
                                    "requests": {"cpu": "50m", "memory": "64Mi"},
                                    "limits": {"cpu": "200m", "memory": "64Mi"},
                                },
                                "readinessProbe": {
                                    "httpGet": {"path": "/nope", "port": "http"},
                                    "initialDelaySeconds": 1,
                                    "periodSeconds": 2,
                                    "failureThreshold": 1,
                                },
                            },
                            {
                                "name": "sidecar",
                                "image": BUSYBOX,
                                "command": ["sh", "-c", "sleep 3600"],
                                "resources": {
                                    "requests": {"cpu": "10m", "memory": "16Mi"},
                                    "limits": {"cpu": "50m", "memory": "32Mi"},
                                },
                            },
                        ]
                    },
                }
            }
        }
    )

SCENARIO = {
    "id": "insane_05_cascading_quota_oom_probe",
    "difficulty": "insane",
    "summary": "Tight quota + OOM-prone limits + failing readiness",
    "inject": inject_insane_05_cascading_quota_oom_probe,
    "set": "eval",
}

