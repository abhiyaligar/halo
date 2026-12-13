"""Offline checks for the interactive Modal and Daytona controls."""

from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import tui


class TuiTest(unittest.TestCase):
    def test_modal_endpoint_rejects_credentials_and_non_modal_hosts(self):
        self.assertEqual(
            tui.valid_modal_root("https://workspace--serve.modal.direct/v1/"),
            "https://workspace--serve.modal.direct",
        )
        for url in ("https://other.example", "https://user@app.modal.direct", "http://app.modal.direct"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                tui.valid_modal_root(url)

    def test_finds_a_modal_cli_endpoint_wrapped_over_two_lines(self):
        self.assertEqual(
            tui.extract_modal_url(
                "    https://workspace--app-serve.us-east.\n"
                "        modal.run (unauthenticated)\n"
                "https://modal.com/apps/workspace/main/deployed/app"
            ),
            "https://workspace--app-serve.us-east.modal.run",
        )

    def test_recovers_endpoint_of_saved_app_from_modal(self):
        endpoint = "https://workspace--app-serve.us-east.modal.run"
        function = Mock()
        function.get_web_url.return_value = endpoint
        from_name = Mock(return_value=function)
        module = SimpleNamespace(Function=SimpleNamespace(from_name=from_name))
        record = {"app": "test-app", "url": "", "deploy_exit_code": "1"}
        path = Path("serve/run-id")
        with (
            patch.dict(sys.modules, {"modal": module}),
            patch.object(tui, "write_run") as store,
            patch.object(tui, "save_serve_url") as save_url,
        ):
            self.assertEqual(tui.recover_serve_endpoint(path, record), endpoint)
        from_name.assert_called_once_with("test-app", "serve")
        store.assert_called_once_with(path, app="test-app", url=endpoint, deploy_exit_code="0")
        save_url.assert_called_once_with(endpoint)

    def test_deployment_cli_preserves_utf8_stderr_and_the_exit_code(self):
        command = [
            sys.executable, "-B", "-c",
            "import sys; print(chr(0x2713), file=sys.stderr); raise SystemExit(3)",
        ]
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()) as output:
            work = Path(folder)
            log = work / "deploy.log"
            code, text = tui.run_capture(command, cwd=work, env=dict(tui.os.environ), log_path=log)
            self.assertEqual(code, 3)
            self.assertIn(chr(0x2713), text)
            self.assertIn(chr(0x2713), output.getvalue())
            self.assertIn("Modal CLI exit code: 3", log.read_text(encoding="utf-8"))

    def test_failed_smoke_does_not_change_daytona_configuration(self):
        deployment = {
            "url": "https://workspace--serve.modal.direct",
            "repo": "org/adapter",
            "revision": "a" * 40,
            "alias": "adapter",
            "app": "test-serve",
        }
        with (
            patch.dict(tui.os.environ, {"VLLM_API_KEY": "test-key"}),
            patch.object(tui, "read_dotenv", return_value={}),
            patch.object(tui, "run_argv", return_value=1) as launch,
            patch.object(tui, "set_env_keys") as wire,
        ):
            tui.smoke_and_select(deployment, model=tui.BASE_MODEL_NAME)
        wire.assert_not_called()
        command = launch.call_args.args[0]
        self.assertEqual(command[-2:], ["--model", tui.BASE_MODEL_NAME])
        self.assertNotIn("test-key", command)
        self.assertEqual(launch.call_args.kwargs["env"]["HALO_LORA_ALIAS"], "adapter")

    def test_launch_saves_a_distinct_state_path_for_each_eval(self):
        endpoint = {"MODEL_NAME": "gemma", "API_BASE_URL": tui.OPENROUTER_BASE}
        with (
            tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory,
            patch.object(tui, "RUN_ROOT", Path(directory)),
            patch.object(tui, "ask_int", return_value=4),
            patch.object(tui, "ask", return_value="yes"),
            patch.object(tui, "read_dotenv", return_value=endpoint),
            patch.object(tui, "run_py") as launch,
            redirect_stdout(io.StringIO()),
        ):
            tui.action_eval_detach(catalog="eval")
            tui.action_eval_detach(catalog="frozen")
            states = [Path(call.args[0][-1]) for call in launch.call_args_list]
            self.assertNotEqual(states[0].parent, states[1].parent)
            self.assertEqual(tui.read_run(states[0].parent)["catalog"], "eval")
            self.assertEqual(tui.read_run(states[1].parent)["catalog"], "frozen")

    def test_setup_prompts_only_for_missing_credentials_and_hides_the_key(self):
        configured = {"DAYTONA_API_KEY": "saved-daytona", "WHITECIRCLE_ENVIRONMENT_ID": "env-id"}
        with (
            patch.dict(tui.os.environ, {}, clear=True),
            patch.object(tui, "read_dotenv", return_value=configured),
            patch.object(tui, "getpass", return_value="wceu-hidden-test-key") as prompt,
            patch.object(tui, "set_env_keys") as save,
            redirect_stdout(io.StringIO()) as screen,
        ):
            self.assertTrue(tui.ensure_eval_credentials())
        prompt.assert_called_once()
        self.assertIn("WHITECIRCLE_API_KEY", prompt.call_args.args[0])
        save.assert_called_once_with({
            "WHITECIRCLE_API_KEY": "wceu-hidden-test-key",
            "WHITECIRCLE_REGION": "eu",
        })
        self.assertIn("whitecircle.com/docs", screen.getvalue())
        self.assertNotIn("wceu-hidden-test-key", screen.getvalue())

    def test_guided_launch_watches_the_created_run(self):
        serve = Path("deploy-id")
        run = Path("eval-id")
        record = {"alias": "adapter", "url": "https://app.modal.direct"}
        calls = []

        def smoke(*args, **kwargs):
            calls.append("smoke")
            return True

        def launch(*args, **kwargs):
            calls.append("launch")
            return run

        with (
            patch.object(tui, "ensure_eval_credentials", return_value=True),
            patch.object(tui, "ensure_daytona_snapshot", return_value=True),
            patch.object(tui, "ensure_modal_secrets", return_value=True),
            patch.object(tui, "ask", return_value="1"),
            patch.object(tui, "action_modal_deploy", return_value=serve) as deploy,
            patch.object(tui, "read_run", return_value=record),
            patch.object(tui, "smoke_and_select", side_effect=smoke) as verify,
            patch.object(tui, "action_eval_detach", side_effect=launch) as launch_eval,
            patch.object(tui, "menu_run_feed") as observe,
            redirect_stdout(io.StringIO()),
        ):
            tui.run_guided_eval()

        deploy.assert_called_once_with(default_gpu="B200")
        verify.assert_called_once_with(record, model="adapter", guided=True)
        launch_eval.assert_called_once_with(catalog="eval", deployment=serve)
        observe.assert_called_once_with(run)
        self.assertEqual(calls, ["smoke", "launch"])

    def test_guided_launch_stops_if_the_model_smoke_fails(self):
        with (
            patch.object(tui, "ensure_eval_credentials", return_value=True),
            patch.object(tui, "ensure_daytona_snapshot", return_value=True),
            patch.object(tui, "ensure_modal_secrets", return_value=True),
            patch.object(tui, "ask", return_value="1"),
            patch.object(tui, "action_modal_deploy", return_value=Path("deploy-id")),
            patch.object(tui, "read_run", return_value={"alias": "adapter", "url": "https://app.modal.direct"}),
            patch.object(tui, "smoke_and_select", return_value=False),
            patch.object(tui, "action_eval_detach") as launch_eval,
            redirect_stdout(io.StringIO()),
        ):
            tui.run_guided_eval()

        launch_eval.assert_not_called()

    def test_live_feed_refreshes_after_15_seconds_and_stops_when_reports_are_ready(self):
        active = {
            "launched_workers": 8, "expected_workers": 8, "ready_workers": 0, "running": 8,
            "errors": 0, "gone": 0, "unknown": 0, "workers": [],
            "launch_status": "complete", "all_reports_ready": False,
            "episodes": {"completed": 4, "total": 40, "passed": 4, "failed": 0, "startup_failed": 0},
        }
        done = {
            **active, "ready_workers": 8, "running": 0, "all_reports_ready": True,
            "episodes": {"completed": 40, "total": 40, "passed": 20, "failed": 20, "startup_failed": 0},
        }
        poll = Mock(side_effect=[active, done])
        modules = {
            "parallel_runner": SimpleNamespace(status_all_parallel=poll),
            "setup_and_run": SimpleNamespace(load_or_prompt_env=lambda **_: {}),
        }
        state = Path("eval-id/state.json")
        with (
            patch.dict(sys.modules, modules),
            patch.object(tui, "clear"),
            patch.object(tui.time, "monotonic", side_effect=[10.0, 10.0, 25.0]),
            patch.object(tui.time, "sleep") as sleep,
            redirect_stdout(io.StringIO()) as screen,
        ):
            tui.show_eval_progress(state, repeat=True)
        self.assertEqual(poll.call_count, 2)
        self.assertEqual(poll.call_args.kwargs, {"state_path": state, "quiet": True, "backup_artifacts": True})
        sleep.assert_called_once_with(15)
        self.assertIn("Cases complete 4/40", screen.getvalue())
        self.assertIn("Cases complete 40/40", screen.getvalue())

    def test_main_menu_has_four_actions(self):
        with (
            patch.object(tui, "header"),
            patch.object(tui, "ask", side_effect=["1", "2", "3", "4", "0"]),
            patch.object(tui, "run_guided_eval") as run,
            patch.object(tui, "menu_run_feed") as observe,
            patch.object(tui, "action_eval_manage") as results,
            patch.object(tui, "menu_infrastructure") as infrastructure,
            redirect_stdout(io.StringIO()) as screen,
        ):
            self.assertEqual(tui.main(), 0)
        for action in (run, observe, results, infrastructure):
            action.assert_called_once()
        for label in ("Run the 40-case eval", "Observe a run", "Results and cleanup", "Infrastructure and training"):
            self.assertIn(label, screen.getvalue())
        self.assertNotIn("  5)", screen.getvalue())


if __name__ == "__main__":
    unittest.main()
