"""Eval fault: mid_05_nginx_conf_listen."""
from __future__ import annotations
from faults.utils.nginx import replace_nginx_conf

def inject_mid_05_nginx_conf_listen() -> None:
    replace_nginx_conf(listen=8080)

SCENARIO = {
    "id": "mid_05_nginx_conf_listen",
    "difficulty": "mid",
    "summary": "nginx listens on 8080 while Service expects 80",
    "inject": inject_mid_05_nginx_conf_listen,
    "set": "eval",
}

