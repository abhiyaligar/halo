"""Train gym fault set (one module per inject)."""

from __future__ import annotations

import importlib
import pkgutil
from typing import Any

SCENARIOS: dict[str, dict[str, Any]] = {}


def _load() -> None:
    package = __name__
    for mod in pkgutil.iter_modules(__path__):
        if mod.name.startswith("_"):
            continue
        m = importlib.import_module(f"{package}.{mod.name}")
        scen = getattr(m, "SCENARIO", None)
        if not isinstance(scen, dict) or "id" not in scen:
            continue
        SCENARIOS[scen["id"]] = {
            "difficulty": scen["difficulty"],
            "summary": scen["summary"],  # host/logging only — never shown to the agent
            "inject": scen["inject"],
            "set": scen.get("set", "gym"),
        }


_load()
