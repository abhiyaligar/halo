"""Independent K8s fault package: utils + eval set + train gym."""

from __future__ import annotations

from typing import Any

from faults.eval import SCENARIOS as EVAL_SCENARIOS
from faults.gym import SCENARIOS as GYM_SCENARIOS
from faults.utils.constants import DIFFICULTY_ORDER

SCENARIOS: dict[str, dict[str, Any]] = {**EVAL_SCENARIOS, **GYM_SCENARIOS}


def scenario_ids(*, catalog: str | None = "eval") -> list[str]:
    """Return scenario ids. catalog: eval | gym | all."""
    if catalog in (None, "all"):
        pool = SCENARIOS
    elif catalog == "eval":
        pool = EVAL_SCENARIOS
    elif catalog == "gym":
        pool = GYM_SCENARIOS
    else:
        raise ValueError(f"unknown catalog: {catalog}")
    ordered: list[str] = []
    for diff in DIFFICULTY_ORDER:
        ids = [sid for sid, meta in pool.items() if meta["difficulty"] == diff]
        ordered.extend(sorted(ids))
    rest = sorted(sid for sid in pool if sid not in ordered)
    ordered.extend(rest)
    return ordered


def difficulty_counts(catalog: str = "eval") -> dict[str, int]:
    ids = scenario_ids(catalog=catalog)
    counts = {d: 0 for d in DIFFICULTY_ORDER}
    for sid in ids:
        diff = SCENARIOS[sid]["difficulty"]
        counts[diff] = counts.get(diff, 0) + 1
    return counts
