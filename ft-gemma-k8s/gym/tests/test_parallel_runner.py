"""Pure checks for parallel evaluation sharding and progress aggregation."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from httpx import RemoteProtocolError

import parallel_runner
from host import run_state
from parallel_runner import (
    shard_faults,
    summarize_parallel_progress,
    validate_fault_shards,
)


class ParallelRunnerTest(unittest.TestCase):
    def test_forty_cases_split_across_eight_workers_without_overlap(self):
        cases = [f"case_{index:02d}" for index in range(40)]
        shards = shard_faults(cases, 8)

        self.assertEqual(len(shards), 8)
        self.assertEqual([len(shard) for shard in shards], [5] * 8)
        validate_fault_shards(cases, shards)
        self.assertEqual(len({case for shard in shards for case in shard}), 40)

    def test_duplicate_case_input_is_rejected(self):
        with self.assertRaises(ValueError):
            shard_faults(["case_a", "case_a"], 8)

    def test_progress_keeps_expected_case_total_and_ready_worker_count(self):
        cases = [f"case_{index:02d}" for index in range(40)]
        shards = shard_faults(cases, 8)
        worker_states = [
            {"worker_id": index, "faults": shard}
            for index, shard in enumerate(shards)
        ]
        worker_rows = [
            {
                "phase": "done" if index < 3 else "running",
                "report_ready": index < 3,
                "running": index >= 3,
            }
            for index in range(8)
        ]
        manifest = {
            "expected_faults": cases,
            "shard_first_faults": [shard[0] for shard in shards],
        }

        progress = summarize_parallel_progress(manifest, worker_states, worker_rows)

        self.assertEqual(progress["expected_cases"], 40)
        self.assertEqual(progress["assigned_cases"], 40)
        self.assertEqual(progress["expected_workers"], 8)
        self.assertEqual(progress["launched_workers"], 8)
        self.assertEqual(progress["ready_workers"], 3)
        self.assertTrue(progress["shards_disjoint"])
        self.assertEqual(progress["unassigned_cases"], [])

    def test_detached_states_use_same_legacy_paths_and_keep_scoped_runs_separate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parallel = root / "last_parallel_detach.json"
            routes = root / "last_provider_routes.json"
            single = root / "last_detach.json"
            scoped = root / "state.json"
            run_state.write_json_atomic(parallel, {"states": [{"sandbox_id": "shared"}]})
            routes.write_text(json.dumps([{"states": [
                {"sandbox_id": "shared"}, {"sandbox_id": "route"},
            ]}]), encoding="utf-8")
            run_state.write_json_atomic(single, {"sandbox_id": "single"})
            run_state.write_json_atomic(scoped, {"states": [{"sandbox_id": "scoped"}]})
            with (
                patch.object(run_state, "PARALLEL_DETACH_STATE", parallel),
                patch.object(run_state, "PROVIDER_ROUTES_STATE", routes),
                patch.object(run_state, "DETACH_STATE", single),
            ):
                legacy_workers = run_state.load_parallel_detach_states()
                scoped_workers = run_state.load_parallel_detach_states(scoped)
            self.assertEqual([worker["sandbox_id"] for worker in legacy_workers], ["shared", "route", "single"])
            self.assertEqual(scoped_workers, [{"sandbox_id": "scoped"}])
            self.assertEqual(run_state.run_artifact_root(scoped), root / "state-artifacts")

    def test_parallel_launch_uses_returned_worker_state_not_legacy_state_file(self):
        selected = ["case_a", "case_b"]

        def launch_worker(_, *, mode, faults, write_legacy_state):
            self.assertFalse(write_legacy_state)
            return {
                "sandbox_id": f"sandbox-{faults[0]}",
                "mode": mode,
                "faults": faults,
            }

        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            with (
                patch.object(parallel_runner.host, "apply_catalog"),
                patch.object(parallel_runner.host, "guard_teacher_catalog"),
                patch.object(parallel_runner.host, "guard_teacher_faults"),
                patch.dict(
                    parallel_runner.host.SCENARIO_META,
                    {case: {"set": "eval"} for case in selected},
                ),
                patch.object(
                    parallel_runner.host,
                    "run_detached_suite",
                    side_effect=launch_worker,
                ),
                patch.object(
                    parallel_runner.host,
                    "DETACH_STATE",
                    SimpleNamespace(
                        read_text=lambda *_args, **_kwargs: self.fail(
                            "parallel launch must not read the shared legacy state"
                        )
                    ),
                ),
                patch.dict(os.environ, {"HALO_SANDBOX_STAGGER_SECONDS": "0"}),
            ):
                result = parallel_runner.run_parallel_suite(
                    catalog="eval",
                    sandboxes=2,
                    mode="2",
                    faults=selected,
                    values={"MODEL_NAME": "test-model"},
                    state_path=state_path,
                )

            self.assertEqual(
                [state["sandbox_id"] for state in result["states"]],
                ["sandbox-case_a", "sandbox-case_b"],
            )
            self.assertTrue(state_path.is_file())
            self.assertEqual(list(Path(temp_dir).glob("*.tmp")), [])

    def test_sync_retries_disconnected_upload_before_extracting(self):
        host = parallel_runner.host
        sandbox = Mock()
        disconnected = RuntimeError("Failed to upload files")
        disconnected.__cause__ = RemoteProtocolError("Server disconnected without sending a response")
        local_files = []

        def upload(local_path, remote_path, *, timeout):
            local_files.append(Path(local_path))
            self.assertTrue(local_files[-1].is_file())
            self.assertEqual(remote_path, "/tmp/halo_sync.tgz")
            self.assertEqual(timeout, 45)
            if len(local_files) == 1:
                raise disconnected

        sandbox.fs.upload_file.side_effect = upload
        with (
            patch.object(host, "_fault_package_files", return_value=[]),
            patch.object(host, "_exec", return_value=(0, "", "")) as extract,
            patch.object(host.time, "sleep") as sleep,
        ):
            host.sync_agent_scripts(sandbox, faults=["case_a"])

        self.assertEqual(len(local_files), 2)
        self.assertEqual(local_files[0], local_files[1])
        self.assertFalse(local_files[0].exists())
        extract.assert_called_once()
        sleep.assert_called_once_with(2)

    def test_upload_retry_limit_and_permanent_errors(self):
        host = parallel_runner.host
        cases = [
            (RemoteProtocolError("Server disconnected without sending a response"), 3),
            (RuntimeError("permission denied"), 1),
        ]
        for error, attempts in cases:
            with self.subTest(error=error):
                sandbox = Mock()
                sandbox.fs.upload_file.side_effect = error
                with patch.object(host.time, "sleep") as sleep, self.assertRaises(type(error)):
                    host._upload_agent_archive(sandbox, "archive.tgz", "/tmp/halo_sync.tgz")
                self.assertEqual(sandbox.fs.upload_file.call_count, attempts)
                self.assertEqual(sleep.call_args_list, [call(2), call(4)][:attempts - 1])

    def test_failed_sync_rolls_back_only_the_unstarted_sandbox(self):
        host = parallel_runner.host
        sandbox = Mock(id="new-worker")
        daytona = Mock()
        daytona.v0.create.return_value = sandbox
        with (
            patch.object(host, "import_daytona", return_value=(None, None, Mock(), Mock())),
            patch.object(host, "sandbox_env", return_value={}),
            patch.object(host, "_optional_resources", return_value={}),
            patch.object(host, "_detach_lifecycle_kwargs", return_value={}),
            patch.object(host, "build_daytona_client", return_value=daytona),
            patch.object(host, "sync_agent_scripts", side_effect=RuntimeError("upload failed")),
            patch.object(host, "start_k8s_in_sandbox") as start_k8s,
            patch.object(host, "_exec_with_retry") as start_suite,
        ):
            with self.assertRaisesRegex(SystemExit, "new-worker failed during agent archive"):
                host.run_detached_suite({}, mode="2", faults=["case_a"], write_legacy_state=False)
        daytona.v0.delete.assert_called_once_with(sandbox)
        daytona.close.assert_called_once()
        start_k8s.assert_not_called()
        start_suite.assert_not_called()

    def test_partial_launch_records_failure_and_keeps_started_worker(self):
        host = parallel_runner.host
        selected = ["case_a", "case_b"]
        first = {"sandbox_id": "started"}
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            with (
                patch.object(host, "apply_catalog"),
                patch.dict(host.SCENARIO_META, {case: {"set": "eval"} for case in selected}),
                patch.object(host, "run_detached_suite", side_effect=[first, SystemExit("upload failed")]),
                patch.dict(os.environ, {"HALO_SANDBOX_STAGGER_SECONDS": "0"}),
            ):
                launch = parallel_runner.run_parallel_suite(
                    catalog="eval", sandboxes=2, mode="2", faults=selected, values={}, state_path=state_path,
                )
            self.assertEqual(json.loads(state_path.read_text(encoding="utf-8")), launch)
        self.assertEqual(launch["launch_status"], "partial")
        self.assertEqual([state["sandbox_id"] for state in launch["states"]], ["started"])
        self.assertEqual(launch["launch_error"], {"worker_id": 1, "faults": ["case_b"], "message": "upload failed"})

    def test_status_poll_backs_up_artifacts_only_when_enabled(self):
        state = {
            "worker_id": 0,
            "sandbox_id": "sandbox-a",
            "faults": ["case_a"],
            "mode": "2",
        }
        status_row = {
            "ok": True,
            "sandbox_id": "sandbox-a",
            "worker_id": 0,
            "faults": ["case_a"],
            "running": True,
            "report_ready": False,
            "phase": "running",
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "run.json"
            state_path.write_text(json.dumps({"expected_faults": ["case_a"]}), encoding="utf-8")
            with (
                patch.object(parallel_runner, "load_parallel_detach_states", return_value=[state]),
                patch.object(parallel_runner.host, "detached_status", return_value=status_row),
                patch.object(
                    parallel_runner.host,
                    "backup_detached_artifacts",
                    return_value={
                        "episodes_added": 1,
                        "active_updated": True,
                        "report_updated": False,
                        "errors": 0,
                    },
                ) as backup,
            ):
                summary = parallel_runner.status_all_parallel(
                    {}, state_path=state_path, quiet=True, backup_artifacts=True
                )

        backup.assert_called_once()
        self.assertEqual(summary["artifact_backup"]["episodes_added"], 1)
        self.assertEqual(summary["artifact_backup"]["active_updated_workers"], 1)

    def test_artifact_backup_preserves_good_files_and_ignores_missing_downloads(self):
        state = {"sandbox_id": "sandbox-a", "faults": ["case_a"], "mode": "2"}
        sandbox = SimpleNamespace(
            fs=SimpleNamespace(download_file=unittest.mock.Mock(side_effect=FileNotFoundError("404")))
        )
        client = SimpleNamespace(
            v0=SimpleNamespace(get=lambda _sid: sandbox),
            close=lambda: None,
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            out_dir = Path(temp_dir)
            episode = out_dir / "episode_case_a.json"
            good = json.dumps(
                {
                    "fault_family": "case_a",
                    "success": True,
                    "turns": 1,
                    "trajectory": [],
                    "turn_records": [],
                }
            )
            episode.write_text(good, encoding="utf-8")
            with (
                patch.object(parallel_runner.host, "build_daytona_client", return_value=client),
                patch.object(parallel_runner.host, "_exec", return_value=(0, "episode_case_a.json", "")),
            ):
                result = parallel_runner.host.backup_detached_artifacts(
                    {}, state_override=state, out_dir=out_dir
                )
            self.assertEqual(episode.read_text(encoding="utf-8"), good)
            sandbox.fs.download_file.assert_not_called()
            self.assertEqual(result["episodes_added"], 0)

        with tempfile.TemporaryDirectory() as temp_dir:
            out_dir = Path(temp_dir)
            sandbox.fs.download_file = unittest.mock.Mock(
                return_value=b'{"fault_family":"case_a"}'
            )
            with (
                patch.object(parallel_runner.host, "build_daytona_client", return_value=client),
                patch.object(parallel_runner.host, "_exec", return_value=(0, "episode_case_a.json", "")),
            ):
                result = parallel_runner.host.backup_detached_artifacts(
                    {}, state_override=state, out_dir=out_dir
                )
            self.assertFalse((out_dir / "episode_case_a.json").exists())
            self.assertEqual(result["episodes_added"], 0)

        with tempfile.TemporaryDirectory() as temp_dir:
            out_dir = Path(temp_dir)
            sandbox.fs.download_file = unittest.mock.Mock(
                side_effect=FileNotFoundError("404")
            )
            with (
                patch.object(parallel_runner.host, "build_daytona_client", return_value=client),
                patch.object(parallel_runner.host, "_exec", return_value=(0, "episode_case_a.json", "")),
            ):
                result = parallel_runner.host.backup_detached_artifacts(
                    {}, state_override=state, out_dir=out_dir
                )
            self.assertFalse((out_dir / "episode_case_a.json").exists())
            self.assertEqual(result["episodes_added"], 0)

    def test_active_artifact_backup_rejects_older_turns(self):
        state = {"sandbox_id": "sandbox-a", "faults": ["case_a"], "mode": "2"}
        active = {
            "fault_family": "case_a",
            "turn": 3,
            "updated_at": 3.0,
            "phase": "running",
            "recent_messages": [],
        }
        sandbox = SimpleNamespace(
            fs=SimpleNamespace(download_file=lambda _path: json.dumps({
                **active,
                "turn": 2,
                "updated_at": 2.0,
            }))
        )
        client = SimpleNamespace(
            v0=SimpleNamespace(get=lambda _sid: sandbox),
            close=lambda: None,
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            out_dir = Path(temp_dir)
            active_path = out_dir / "active_episode.json"
            active_path.write_text(json.dumps(active), encoding="utf-8")
            with (
                patch.object(parallel_runner.host, "build_daytona_client", return_value=client),
                patch.object(parallel_runner.host, "_exec", return_value=(0, "active_episode.json", "")),
            ):
                result = parallel_runner.host.backup_detached_artifacts(
                    {}, state_override=state, out_dir=out_dir
                )
            self.assertEqual(json.loads(active_path.read_text(encoding="utf-8"))["turn"], 3)
            self.assertFalse(result["active_updated"])

    def test_artifact_lock_serializes_same_worker_downloads(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            lock = parallel_runner._artifact_lock(Path(temp_dir) / "worker")
            active = 0
            maximum = 0
            counter_lock = threading.Lock()

            def download():
                nonlocal active, maximum
                with lock:
                    with counter_lock:
                        active += 1
                        maximum = max(maximum, active)
                    time.sleep(0.01)
                    with counter_lock:
                        active -= 1

            threads = [threading.Thread(target=download) for _ in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()

        self.assertEqual(maximum, 1)


if __name__ == "__main__":
    unittest.main()
