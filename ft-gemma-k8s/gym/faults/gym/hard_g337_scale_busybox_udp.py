"""Gym train fault: hard_g337_scale_busybox_udp."""
from __future__ import annotations

from faults.utils.k8s import kubectl, patch_deployment, patch_service
from faults.utils.constants import BUSYBOX, DEPLOYMENT, NAMESPACE, NODE_PORT, SERVICE

def inject_hard_g337_scale_busybox_udp() -> None:
    kubectl("scale", "deployment", DEPLOYMENT, "-n", NAMESPACE, "--replicas=0", "--timeout=30s")
    from faults.utils.constants import BUSYBOX
    patch_deployment({
        "spec": {"template": {"spec": {"containers": [{
            "name": "web",
            "image": BUSYBOX,
            "imagePullPolicy": "IfNotPresent",
            "command": ["sleep", "3600"],
            "args": []
        }]}}}
    })
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": "http", "nodePort": NODE_PORT, "protocol": "UDP"
    }]}})

SCENARIO = {
    "id": "hard_g337_scale_busybox_udp",
    "difficulty": "hard",
    "summary": 'scaled to 0, busybox image, and UDP Service',
    "inject": inject_hard_g337_scale_busybox_udp,
    "set": "gym",
}
