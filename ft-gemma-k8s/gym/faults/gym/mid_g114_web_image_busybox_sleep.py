"""Gym train fault: mid_g114_web_image_busybox_sleep."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment
from faults.utils.constants import BUSYBOX

def inject_mid_g114_web_image_busybox_sleep() -> None:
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

SCENARIO = {
    "id": "mid_g114_web_image_busybox_sleep",
    "difficulty": "mid",
    "summary": 'web image is swapped for busybox sleep, so nothing accepts HTTP',
    "inject": inject_mid_g114_web_image_busybox_sleep,
    "set": "gym",
}
