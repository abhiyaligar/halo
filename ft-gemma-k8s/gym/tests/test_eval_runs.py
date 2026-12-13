"""Check that detached-run reports use matching cases and worker artifacts."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from host import eval_runs


class EvalRunsTest(unittest.TestCase):
    def test_compares_completed_cases_from_each_run_own_artifacts(self):
        case_ids = ["easy_01", "insane_31", "insane_32"]
        metadata = {
            case: {"set": "eval" if case == "easy_01" else "cascading"}
            for case in case_ids
        }
        state = {"catalog": "eval", "expected_faults": case_ids}
        catalog = SimpleNamespace(load_scenarios=lambda _: (case_ids, metadata))
        current = [
            {"fault_family": "easy_01", "success": True, "reward": 1},
            {"fault_family": "insane_31", "outcome": "startup_failed"},
        ]
        baseline = [
            {"fault_family": case, "turns": 3, "success": False} for case in case_ids
        ]

        def load_worker_rows(_, artifact_root):
            self.assertEqual(artifact_root.name, "state-artifacts")
            if artifact_root.parent.name == "current":
                return current
            self.assertEqual(artifact_root.parent.name, "baseline")
            return baseline

        with (
            patch.dict(sys.modules, {"setup_and_run": catalog}),
            patch.object(eval_runs, "_read_state", return_value=state),
            patch.object(eval_runs, "_worker_rows", side_effect=load_worker_rows),
        ):
            report = eval_runs.summarize_state(
                Path("current/state.json"),
                baseline_state_path=Path("baseline/state.json"),
            )

        self.assertEqual(report["frozen"]["passed"], 1)
        self.assertEqual(report["cascading"]["infra"], 1)
        self.assertEqual(report["cascading"]["incomplete"], 1)
        comparison = report["comparison"]["overall"]
        self.assertEqual(comparison["comparable"], 1)
        self.assertEqual(comparison["gained_cases"], ["easy_01"])
        self.assertEqual(comparison["lost_cases"], [])


if __name__ == "__main__":
    unittest.main()
