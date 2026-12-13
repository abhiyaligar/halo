"""Independent K8s fault package: utils + eval set + train gym."""

from __future__ import annotations

import re
from typing import Any

from faults.cascading import SCENARIOS as CASCADING_SCENARIOS
from faults.eval import SCENARIOS as EVAL_SCENARIOS
from faults.gym import SCENARIOS as GYM_SCENARIOS
from faults.utils.constants import DIFFICULTY_ORDER

SCENARIOS: dict[str, dict[str, Any]] = {**EVAL_SCENARIOS, **GYM_SCENARIOS, **CASCADING_SCENARIOS}

_GNUM_RE = re.compile(r"^(?:easy|mid|hard|insane)_(?:g)?(\d+)_", re.I)


def _scenario_sort_key(sid: str) -> tuple:
    """Sort by numeric gNN so hard_g51…hard_g100 stay in index order (not lexical)."""
    m = _GNUM_RE.match(sid)
    if m:
        return (int(m.group(1)), sid)
    return (10**9, sid)


def scenario_ids(*, catalog: str | None = "eval") -> list[str]:
    """Return scenario ids. catalog: eval | gym | cascading | all.

    ``eval`` is the scored set: frozen 30 + cascading 10 (=40).
    ``cascading`` remains the 10-only subset for targeted runs.
    """
    if catalog in (None, "all"):
        pool = SCENARIOS
    elif catalog == "eval":
        # Merge cascading into eval so one mode-2 wave covers all 40 scored faults.
        pool = {**EVAL_SCENARIOS, **CASCADING_SCENARIOS}
    elif catalog == "gym":
        pool = GYM_SCENARIOS
    elif catalog == "cascading":
        pool = CASCADING_SCENARIOS
    else:
        raise ValueError(f"unknown catalog: {catalog}")
    ordered: list[str] = []
    for diff in DIFFICULTY_ORDER:
        ids = [sid for sid, meta in pool.items() if meta["difficulty"] == diff]
        ordered.extend(sorted(ids, key=_scenario_sort_key))
    rest = sorted((sid for sid in pool if sid not in ordered), key=_scenario_sort_key)
    ordered.extend(rest)
    return ordered


def difficulty_counts(catalog: str = "eval") -> dict[str, int]:
    ids = scenario_ids(catalog=catalog)
    counts = {d: 0 for d in DIFFICULTY_ORDER}
    for sid in ids:
        diff = SCENARIOS[sid]["difficulty"]
        counts[diff] = counts.get(diff, 0) + 1
    return counts
