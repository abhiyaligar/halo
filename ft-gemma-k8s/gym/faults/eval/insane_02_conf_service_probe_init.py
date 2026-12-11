"""Eval fault: insane_02_conf_service_probe_init."""
from __future__ import annotations
from faults.utils.k8s import patch_deployment, patch_service
from faults.utils.nginx import replace_nginx_conf
from faults.utils.constants import SERVICE, NODE_PORT, BUSYBOX

def inject_insane_02_conf_service_probe_init() -> None:
    replace_nginx_conf(listen=8080, health_path="/healthz", restart=False)
    patch_deployment(
        {
            "spec": {
                "template": {
                    "spec": {
                        "initContainers": [
                            {
                                "name": "bootstrap",
                                "image": BUSYBOX,
                                "command": ["sh", "-c", "sleep 2; exit 1"],
                                "resources": {
                                    "requests": {"cpu": "10m", "memory": "16Mi"},
                                    "limits": {"cpu": "50m", "memory": "32Mi"},
                                },
                            }
                        ],
                        "containers": [
                            {
                                "name": "web",
                                "ports": [{"name": "http", "containerPort": 80}],
                                "readinessProbe": {
                                    "httpGet": {"path": "/healthz", "port": 80},
                                    "initialDelaySeconds": 1,
                                    "periodSeconds": 2,
                                    "failureThreshold": 1,
                                },
                            }
                        ],
                    }
                }
            }
        }
    )
    patch_service(SERVICE, {"spec": {"ports": [{"name": "http", "port": 80, "targetPort": 80, "nodePort": NODE_PORT}]}})

SCENARIO = {
    "id": "insane_02_conf_service_probe_init",
    "difficulty": "insane",
    "summary": "Wrong listen port + init failure + probe/service port confusion",
    "inject": inject_insane_02_conf_service_probe_init,
    "set": "eval",
}

