"""Offline checks for matched cloud eval seed and score handling."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import compare_modal_eval as comparison


class CompareModalEvalTest(unittest.TestCase):
    def test_sampling_seed_is_forwarded_to_daytona_worker(self):
        values = {
            "MODEL_NAME": comparison.BASE_MODEL_NAME, "API_BASE_URL": "https://example.modal.run/v1",
            "WHITECIRCLE_API_KEY": "test", "WHITECIRCLE_ENVIRONMENT_ID": "test", "HALO_EVAL_SEED": "42",
        }
        env = comparison.host.sandbox_env(values, fault_family="example", mode="2")
        self.assertEqual(env["HALO_EVAL_SEED"], "42")
        values.pop("HALO_EVAL_SEED")
        self.assertNotIn("HALO_EVAL_SEED", comparison.host.sandbox_env(values, fault_family="example", mode="2"))

    def test_main_runs_three_matched_full_seed_pairs(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "test-run"
            with (
                patch.object(comparison, "model_values", return_value={"PROVIDER": "modal"}),
                patch.object(comparison, "run_wave", side_effect=[6, 25, 24, 7, 8, 26]) as wave,
            ):
                code = comparison.main(["--url", "https://example.modal.run", "--output-dir", str(output)])
            self.assertEqual(code, 0)
            self.assertEqual(
                [(call.args[0]["HALO_EVAL_SEED"], call.args[0]["MODEL_NAME"]) for call in wave.call_args_list],
                [("42", comparison.BASE_MODEL_NAME), ("42", "k8s-sre"),
                 ("43", "k8s-sre"), ("43", comparison.BASE_MODEL_NAME),
                 ("44", comparison.BASE_MODEL_NAME), ("44", "k8s-sre")],
            )
            report = json.loads((output / "comparison.json").read_text(encoding="utf-8"))
            self.assertEqual(report["overall"], {"base": 21, "lora": 75, "cases_per_model": 120})

    def test_infrastructure_failure_cannot_count_as_a_model_failure(self):
        report = {
            "overall": {"expected": 40, "passed": 21, "failed": 18, "infra": 1},
            "unexpected_cases": [],
        }
        with patch.object(comparison, "summarize_run", return_value=report):
            with self.assertRaisesRegex(RuntimeError, "unscorable run"):
                comparison.verified_score(Path("state.json"))

    def test_resume_retries_only_infrastructure_cases(self):
        report = {
            "overall": {"expected": 40, "passed": 13, "failed": 26, "infra": 1, "incomplete": 0},
            "unexpected_cases": [],
            "results": [{"case_id": "fixture", "status": "infra"}, {"case_id": "model", "status": "failed"}],
        }
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(comparison, "summarize_run", return_value=report),
            patch.object(comparison, "run_wave", return_value=1) as retry,
        ):
            state_path = Path(temp) / "state.json"
            self.assertEqual(comparison.resume_wave({}, state_path), 14)
            retry.assert_called_once_with({}, state_path.parent / "infrastructure-retry" / "state.json", faults=["fixture"])

    def test_selected_seed_runs_only_one_pair(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "test-run"
            with (
                patch.object(comparison, "model_values", return_value={}),
                patch.object(comparison, "run_wave", side_effect=[15, 24]) as wave,
            ):
                result = comparison.main([
                    "--url", "https://example.modal.run", "--output-dir", str(output), "--seed", "44",
                ])
            self.assertEqual(result, 0)
            self.assertEqual([call.args[0]["HALO_EVAL_SEED"] for call in wave.call_args_list], ["44", "44"])

    def test_finish_existing_does_not_launch_worker_waves(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            for label, model in (("base", comparison.BASE_MODEL_NAME), ("lora", "k8s-sre")):
                wave_dir = output / f"seed-42-{label}"
                wave_dir.mkdir()
                state = {"eval_seed": 42, "model": model, "launch_status": "complete"}
                (wave_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
            with (
                patch.object(comparison, "model_values", return_value={}),
                patch.object(comparison, "verified_score", side_effect=[15, RuntimeError("pending")]),
                patch.object(comparison, "finish_wave", return_value=25) as finish,
                patch.object(comparison, "run_wave") as launch,
            ):
                result = comparison.main([
                    "--url", "https://example.modal.run", "--output-dir", temp, "--seed", "42", "--finish-existing",
                ])
            self.assertEqual(result, 0)
            finish.assert_called_once()
            launch.assert_not_called()
