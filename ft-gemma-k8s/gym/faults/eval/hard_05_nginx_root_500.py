"""Eval fault: hard_05_nginx_root_500."""
from __future__ import annotations
from faults.utils.nginx import replace_nginx_conf

def inject_hard_05_nginx_root_500() -> None:
    replace_nginx_conf(listen=80, root_ok=False)

SCENARIO = {
    "id": "hard_05_nginx_root_500",
    "difficulty": "hard",
    "summary": "nginx / returns 500 while /healthz is fine",
    "inject": inject_hard_05_nginx_root_500,
    "set": "eval",
}

