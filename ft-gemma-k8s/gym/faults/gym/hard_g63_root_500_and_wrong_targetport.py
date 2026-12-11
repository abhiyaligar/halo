"""Gym train fault: hard_g63_root_500_and_wrong_targetport."""
from __future__ import annotations
from faults.utils.nginx import replace_nginx_conf
from faults.utils.k8s import patch_service
from faults.utils.constants import SERVICE, NODE_PORT

def inject_hard_g63_root_500_and_wrong_targetport() -> None:
    replace_nginx_conf(listen=80, root_ok=False, restart=True)
    patch_service(SERVICE, {"spec": {"ports": [{
        "name": "http", "port": 80, "targetPort": 8080, "nodePort": NODE_PORT
    }]}})

SCENARIO = {
    "id": "hard_g63_root_500_and_wrong_targetport",
    "difficulty": "hard",
    "summary": 'nginx / returns 500 and Service targetPort 8080',
    "inject": inject_hard_g63_root_500_and_wrong_targetport,
    "set": "gym"
}
