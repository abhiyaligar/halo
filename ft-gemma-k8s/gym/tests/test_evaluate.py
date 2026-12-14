"""Offline checks for the local evaluator entry point."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import evaluate


class EvaluateTest(unittest.TestCase):
    def test_model_seed_and_full_catalog_are_passed_to_suite(self) -> None:
        for complete in (True, False):
            with self.subTest(complete=complete), tempfile.TemporaryDirectory() as temp:
                config = Path(temp) / "kubeconfig"
                config.touch()
                output = Path(temp) / "results"

                def run_suite(command, *, env, check):
                    faults = command[-1].split(",")
                    self.assertEqual(faults, evaluate.scenario_ids(catalog="eval"))
                    self.assertEqual(len(set(faults)), 40)
                    self.assertEqual(env["MODEL_NAME"], "k8s-sre")
                    self.assertEqual(env["HALO_EVAL_SEED"], "43")
                    self.assertEqual(env["HALO_DISABLE_WHITECIRCLE_LOGGING"], "1")
                    rows = [{"fault_family": fault, "verifier": {}} for fault in faults]
                    if not complete:
                        rows[-1]["verifier"] = None
                    report = {"results": rows, "credit_exhausted": False, "passed": 1}
                    (output / "report.json").write_text(json.dumps(report), encoding="utf-8")

                with (
                    patch("evaluate.build_opener"),
                    patch("evaluate.json.load", return_value={"data": [{"id": "k8s-sre"}]}),
                    patch("evaluate.check_cluster"),
                    patch("evaluate.subprocess.run", side_effect=run_suite),
                ):
                    result = evaluate.main([
                        "--model", "k8s-sre", "--seed", "43", "--output-dir", str(output),
                        "--kubeconfig", str(config),
                    ])

                self.assertEqual(result, 0 if complete else 1)
                report = json.loads((output / "report.json").read_text(encoding="utf-8"))
                self.assertEqual(report["complete"], complete)
                self.assertEqual(report["seed"], 43)

    def test_cluster_preflight_rejects_existing_workload_namespace(self) -> None:
        with patch("evaluate.subprocess.run") as run:
            run.side_effect = [
                unittest.mock.Mock(stdout="https://127.0.0.1:6443"),
                unittest.mock.Mock(stdout="namespace/prod-app"),
            ]
            with self.assertRaisesRegex(ValueError, "fresh disposable cluster"):
                evaluate.check_cluster({})

    def test_preflight_checks_one_seeded_model_request_without_launching_the_suite(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "kubeconfig"
            config.touch()
            with (
                patch("evaluate.build_opener"),
                patch("evaluate.json.load", return_value={"data": [{"id": "k8s-sre"}]}),
                patch("evaluate.check_cluster"),
                patch("evaluate.check_runtime") as check_runtime,
                patch("evaluate.subprocess.run") as run_suite,
            ):
                result = evaluate.main([
                    "--model", "k8s-sre", "--seed", "43", "--kubeconfig", str(config), "--preflight",
                ])
            self.assertEqual(result, 0)
            check_runtime.assert_called_once_with("http://127.0.0.1:8000/v1", "k8s-sre", 43)
            run_suite.assert_not_called()
