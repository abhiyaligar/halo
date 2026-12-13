"""Gym train fault: hard_g271_quit_test_pull_never."""
from __future__ import annotations

from faults.utils.k8s import patch_deployment

def inject_hard_g271_quit_test_pull_never() -> None:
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
                "containers": [{
                    "name": "web",
                    "args": ["-t", "-c", "/etc/nginx/conf.d/default.conf"],
                    "workingDir": "/tmp",
                    "imagePullPolicy": "IfNotPresent"
                }]
            }}}
        }
    )
    patch_deployment(
        {
            "spec": {"template": {"spec": {
                "containers": [{
                    "name": "web",
                    "image": "nginx:1.25-alpine-not-present-locally",
                    "imagePullPolicy": "Never"
                }]
            }}}
        }
    )

SCENARIO = {
    "id": "hard_g271_quit_test_pull_never",
    "difficulty": "hard",
    "summary": 'args quit, args config-test, and imagePullPolicy Never are stacked on web',
    "inject": inject_hard_g271_quit_test_pull_never,
    "set": "gym",
}
