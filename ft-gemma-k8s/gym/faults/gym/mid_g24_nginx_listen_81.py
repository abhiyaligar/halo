"""Gym train fault: mid_g24_nginx_listen_81."""
from __future__ import annotations
from faults.utils.nginx import replace_nginx_conf

def inject_mid_g24_nginx_listen_81() -> None:
    replace_nginx_conf(listen=81, restart=True)

SCENARIO = {
    "id": "mid_g24_nginx_listen_81",
    "difficulty": "mid",
    "summary": 'nginx listens on 81; containerPort still 80',
    "inject": inject_mid_g24_nginx_listen_81,
    "set": "gym"
}
