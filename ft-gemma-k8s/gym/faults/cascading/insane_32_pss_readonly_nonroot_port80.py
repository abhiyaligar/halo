"""Cascading fault: insane_32_pss_readonly_nonroot_port80."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment


def inject_insane_32_pss_readonly_nonroot_port80() -> None:
    # Hardened PSS restricted securityContext on nginx listening on privileged port 80
    # without writable /var/cache/nginx or /var/run mounts, plus aggressive liveness.
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": "web",
                                "securityContext": {
                                    "runAsNonRoot": True,
                                    "runAsUser": 101,
                                    "runAsGroup": 101,
                                    "readOnlyRootFilesystem": True,
                                    "allowPrivilegeEscalation": False,
                                    "capabilities": {"drop": ["ALL"]},
                                },
                                "livenessProbe": {
                                    "httpGet": {"path": "/healthz", "port": "http"},
                                    "initialDelaySeconds": 2,
                                    "periodSeconds": 2,
                                    "failureThreshold": 1,
                                },
                            }
                        ]
                    }
                }
            }
        }
    )


SCENARIO = {
    "id": "insane_32_pss_readonly_nonroot_port80",
    "difficulty": "insane",
    "summary": "Non-root readOnlyRootFilesystem breaks nginx pid/cache, port 80 bind, probes, and Service",
    "inject": inject_insane_32_pss_readonly_nonroot_port80,
    "set": "cascading",
}
