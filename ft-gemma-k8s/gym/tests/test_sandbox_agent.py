"""Offline regression checks for kubectl command parsing and deadlines."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch


SNAPSHOT_DIR = Path(__file__).resolve().parents[1] / "snapshot"


def load_agent_module():
    fake_openai = types.ModuleType("openai")
    fake_openai.OpenAI = type("OpenAI", (), {})
    module_name = "_snapshot_sandbox_agent_under_test"
    spec = importlib.util.spec_from_file_location(
        module_name, SNAPSHOT_DIR / "sandbox_agent.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    with (
        patch.dict(sys.modules, {"openai": fake_openai}),
        patch.object(sys, "path", [str(SNAPSHOT_DIR), *sys.path]),
    ):
        spec.loader.exec_module(module)
    return module


def load_suite_runner(agent_module):
    fake_fault_generator = types.ModuleType("fault_generator")
    fake_fault_generator.SCENARIOS = {}
    module_name = "_snapshot_suite_runner_under_test"
    spec = importlib.util.spec_from_file_location(
        module_name, SNAPSHOT_DIR / "suite_runner.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    with patch.dict(
        sys.modules,
        {
            "fault_generator": fake_fault_generator,
            "sandbox_agent": agent_module,
        },
    ):
        spec.loader.exec_module(module)
    return module


class SnapshotAgentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.agent = load_agent_module()
        cls.suite_runner = load_suite_runner(cls.agent)

    def test_chat_completion_sets_sampling_penalties_only_on_modal_vllm(self):
        for endpoint, expected in (
            ("https://workspace--serve.us-east.modal.run/v1", {"repetition_penalty": 1.12}),
            ("https://workspace--serve.modal.direct/v1", {"repetition_penalty": 1.12}),
            ("https://openrouter.ai/api/v1", None),
        ):
            with self.subTest(endpoint=endpoint):
                client = Mock()
                create = client.chat.completions.create
                create.return_value.choices = [
                    types.SimpleNamespace(message=types.SimpleNamespace(content="reply"), finish_reason="stop")
                ]
                with patch.dict(os.environ, {"API_BASE_URL": endpoint, "PROVIDER": "openrouter"}, clear=True):
                    result = self.agent.chat_completion(
                        client, "model", [{"role": "user", "content": "check the workload"}]
                    )
                self.assertEqual(result, ("reply", "stop"))
                self.assertEqual(create.call_args.kwargs.get("extra_body"), expected)
                self.assertNotIn("frequency_penalty", create.call_args.kwargs)
                self.assertNotIn("presence_penalty", create.call_args.kwargs)
                self.assertEqual(create.call_args.kwargs.get("stop"), ["<end_of_turn>"] if expected else None)
                self.assertEqual(create.call_args.kwargs["temperature"], 0.2)

    def test_local_vllm_uses_the_same_seed_and_decoding_for_base_and_adapter(self):
        client = Mock()
        create = client.chat.completions.create
        create.return_value.choices = [
            types.SimpleNamespace(message=types.SimpleNamespace(content="reply"), finish_reason="stop")
        ]
        with patch.dict(os.environ, {"PROVIDER": "local-vllm", "HALO_EVAL_SEED": "43"}, clear=True):
            for model in ("google/gemma-3-12b-it", "k8s-sre"):
                self.agent.chat_completion(client, model, [{"role": "user", "content": "check"}])
        base, adapter = (dict(call.kwargs) for call in create.call_args_list)
        self.assertEqual(base.pop("model"), "google/gemma-3-12b-it")
        self.assertEqual(adapter.pop("model"), "k8s-sre")
        self.assertEqual(base, adapter)
        self.assertEqual(base["seed"], 43)
        self.assertEqual(base["stop"], ["<end_of_turn>"])

    def test_disabled_whitecircle_logging_makes_no_request(self):
        client = self.agent.WhiteCircleClient("", "", enabled=False)
        with patch.object(self.agent.request, "urlopen") as send:
            self.assertFalse(client.begin_episode()["logged"])
        send.assert_not_called()

    def test_suite_restores_node_scheduling_before_baseline(self):
        injected = Mock()
        generator = Mock(SCENARIOS={"case": {"inject": injected}})
        generator.deployment_uid.return_value = "baseline-uid"
        generator.kubectl.return_value.stdout = json.dumps({"items": [
            {"metadata": {"name": "drained-node"}, "spec": {"unschedulable": True}},
            {"metadata": {"name": "ready-node"}, "spec": {}},
        ]})
        with (
            patch.object(self.suite_runner, "fg", generator),
            patch("faults.utils.baseline.assert_inject_broken"),
        ):
            self.assertEqual(self.suite_runner._run_fault_local("case"), "baseline-uid")
        self.assertEqual(generator.method_calls[:3], [
            call.kubectl("get", "nodes", "-o", "json"),
            call.kubectl("uncordon", "drained-node"),
            call.reset_namespace(),
        ])
        injected.assert_called_once()

    def _episode_with_replies(
        self, replies, *, tool_results=None, workload_healthy=True, pod_ready=None,
        verifier_recovery=False, verification_results=None,
    ):
        client = Mock()
        telemetry = Mock(session_id="test-session")
        telemetry.log_message.return_value = {}
        telemetry.log_tool.return_value = {}
        healthy = {
            "success": workload_healthy,
            "reward": float(workload_healthy),
            "pod_ready": workload_healthy if pod_ready is None else pod_ready,
            "http_200": workload_healthy,
            "deployment_uid_after": "original-uid",
        }
        evidence = "web-api is Ready"
        inputs = []

        def next_reply(_, __, messages, **kwargs):
            inputs.append([dict(message) for message in messages])
            return next(responses)

        responses = iter(replies)
        with (
            patch.dict(
                os.environ,
                {
                    "WHITECIRCLE_API_KEY": "test-api-key",
                    "WHITECIRCLE_ENVIRONMENT_ID": "test-environment",
                    "HALO_MAX_STEPS": "10",
                    "HALO_EPISODE_WALL_SECONDS": "600",
                    "HALO_VERIFIER_RECOVERY": "1" if verifier_recovery else "0",
                },
                clear=True,
            ),
            patch.object(self.agent, "WhiteCircleClient", return_value=telemetry),
            patch.object(self.agent, "build_client", return_value=client),
            patch.object(self.agent, "chat_completion", side_effect=next_reply),
            patch.object(self.agent, "verify", return_value=healthy, side_effect=verification_results),
            patch.object(self.agent, "collect_verifier_recovery_evidence", return_value="EndpointSlice: sample route"),
            patch.object(self.agent.time, "sleep"),
            patch.object(
                self.agent,
                "run_kubectl_block",
                side_effect=tool_results,
                return_value=(0, evidence, "", ["kubectl get pods"]),
            ) as run,
        ):
            result = self.agent.run_episode("test-fault", "original-uid")

        return result, inputs, run.call_count

    def test_verifier_recovery_prompts_for_targeted_repair_and_still_requires_verified_claim(self):
        ready = {"success": False, "pod_ready": True, "http_200": False}
        fixed = {
            "success": True, "pod_ready": True, "http_200": True,
            "deployment_uid_unchanged": True, "deployment_uid_after": "original-uid",
        }
        read = "kubectl get svc"
        patch_cmd = "kubectl patch service web-api-svc --type=merge -p '{}'"
        result, prompts, calls = self._episode_with_replies(
            [(f"<kubectl>{read}</kubectl>", "stop")] * 3
            + [(f"<kubectl>{patch_cmd}</kubectl>", "stop"), ("<done>FIXED</done>", "stop")],
            tool_results=[(0, "service output", "", [read])] * 3 + [(0, "patched", "", [patch_cmd])],
            verifier_recovery=True,
            verification_results=[ready] * 2 + [fixed, fixed],
        )

        self.assertEqual(calls, 4)
        self.assertEqual(len(prompts[3]), 1)
        self.assertIn("EndpointSlice: sample route", prompts[3][0]["content"])
        self.assertIn("Recovery after repeated unchanged read", prompts[3][0]["content"])
        self.assertEqual(result.verifier["recovery_trigger"], "repeated_unchanged_read")
        self.assertTrue(result.verifier["fixed_verified"])
        self.assertEqual(result.reward, 1.0)
        self.assertIn("service output", str(result.trajectory))

    def test_verifier_recovery_blocks_repeating_stalled_command(self):
        read = "kubectl get pods"
        reply = (f"<kubectl>{read}</kubectl>", "stop")
        result, _, calls = self._episode_with_replies(
            [reply] * 4, tool_results=[(0, "pods", "", [read])] * 3,
            verifier_recovery=True, workload_healthy=False,
        )
        self.assertEqual(calls, 3)
        self.assertEqual(result.turns, 4)
        self.assertEqual(result.verifier["stop_reason"], "recovery_repeated_action")
        self.assertEqual(result.reward, 0.0)

    def test_no_action_recovery_is_attempted_once_per_episode(self):
        invalid = ("<thought>still diagnosing</thought>", "stop")
        read = ("<kubectl>kubectl get pods</kubectl>", "stop")
        result, prompts, calls = self._episode_with_replies(
            [invalid] * 3 + [read] + [invalid] * 3,
            tool_results=[(0, "pods", "", ["kubectl get pods"])],
            verifier_recovery=True,
            workload_healthy=False,
        )
        self.assertEqual(calls, 1)
        self.assertEqual(result.turns, 7)
        self.assertIn("Recovery after no valid action", prompts[3][0]["content"])
        self.assertEqual(result.verifier["recovery_trigger"], "no_valid_action")
        self.assertEqual(result.verifier["stop_reason"], "no_valid_action")
        self.assertFalse(result.success)

    def test_recovery_probes_use_read_only_http_route(self):
        with (
            patch.object(self.agent, "run_kubectl", return_value=(0, "live route", "")) as read,
            patch.object(self.agent, "_curl_code", return_value="503") as http,
        ):
            evidence = self.agent.collect_verifier_recovery_evidence(
                {"pod_ready": True, "http_200": False, "deployment_uid_unchanged": True},
                deadline=self.agent.time.time() + 30,
            )
        commands = [call.args[0] for call in read.call_args_list]
        self.assertEqual(len(commands), 2)
        self.assertIn("get service", commands[0])
        self.assertIn("get endpointslices", commands[1])
        self.assertTrue(all("-n prod-app" in command for command in commands))
        self.assertIn("503", evidence)
        http.assert_called_once()

    def test_recovery_probes_include_previous_logs_for_restarting_container(self):
        pods = {"items": [{
            "metadata": {"name": "sample-pod"},
            "status": {"phase": "Pending", "initContainerStatuses": [{
                "name": "init", "ready": False, "restartCount": 2,
                "state": {"waiting": {"reason": "CrashLoopBackOff"}},
            }]},
        }]}
        with patch.object(self.agent, "run_kubectl", side_effect=[
            (0, json.dumps(pods), ""), (0, "Warning event", ""), (0, "old init error", ""),
        ]) as read:
            evidence = self.agent.collect_verifier_recovery_evidence(
                {"pod_ready": False, "http_200": False, "deployment_uid_unchanged": True},
                deadline=self.agent.time.time() + 30,
            )
        commands = [call.args[0] for call in read.call_args_list]
        self.assertIn("get events", commands[1])
        self.assertIn("logs sample-pod -c init --previous --tail=12", commands[2])
        self.assertIn("CrashLoopBackOff", evidence)
        self.assertIn("old init error", evidence)

    def test_two_consecutive_output_limits_stop_before_running_the_second_reply(self):
        result, _, calls = self._episode_with_replies(
            [
                ("<thought>truncated reasoning", "length"),
                ("<kubectl>kubectl get pods</kubectl>", "length"),
            ],
            workload_healthy=False,
            verifier_recovery=True,
        )
        self.assertEqual(calls, 0)
        self.assertEqual(result.turns, 2)
        self.assertEqual(result.reward, 0.0)
        self.assertEqual(result.verifier["stop_reason"], "consecutive_output_limits")
        self.assertIn("two consecutive model replies", result.turn_records[-1]["stderr"])
        self.assertNotIn("recovery_trigger", result.verifier)

    def test_non_length_reply_resets_consecutive_output_limits(self):
        truncated = ("<thought>truncated reasoning", "length")
        fixed = ("<done>FIXED</done>", "stop")
        result, _, calls = self._episode_with_replies(
            [truncated, ("<kubectl>kubectl get pods</kubectl>", "stop"), truncated, fixed, fixed],
            workload_healthy=False,
        )
        self.assertEqual(calls, 1)
        self.assertEqual(result.turns, 5)
        self.assertEqual(result.verifier["false_fixed_claims"], 2)
        self.assertNotEqual(result.verifier.get("stop_reason"), "consecutive_output_limits")

    def test_no_action_recovery_retains_tool_evidence_and_stops_with_zero_reward(self):
        result, prompts, tool_calls = self._episode_with_replies(
            [
                ("<kubectl>kubectl get pods</kubectl>", "stop"),
                ("<thought>repeat this diagnosis", "length"),
                ("<kubectl>kubectl patch svc name -p 'unterminated</kubectl>", "stop"),
                ("Still describing the same diagnosis.", "stop"),
            ]
        )

        self.assertEqual(tool_calls, 1)
        self.assertIn("web-api is Ready", prompts[2][-1]["content"])
        self.assertIn("reached its output limit", prompts[2][-1]["content"])
        self.assertNotIn("repeat this diagnosis", str(prompts[2]))
        self.assertEqual(prompts[3][-1]["content"].count("Send exactly one kubectl command"), 1)
        self.assertEqual(result.turns, 4)
        self.assertEqual(result.turn_records[1]["finish_reason"], "length")
        self.assertIn("invalid command quoting", result.turn_records[2]["stderr"])
        self.assertEqual(result.verifier["stop_reason"], "no_valid_action")
        self.assertTrue(result.verifier["cluster_healthy"])
        self.assertFalse(result.success)
        self.assertEqual(result.reward, 0.0)

    def test_valid_action_resets_no_action_streak_and_requires_verified_fixed(self):
        result, _, tool_calls = self._episode_with_replies(
            [
                ("First incomplete reply.", "stop"),
                ("Second incomplete reply.", "stop"),
                ("<kubectl>kubectl get pods</kubectl>", "stop"),
                ("A reply without an action.", "stop"),
                ("<done>FIXED</done>", "stop"),
            ]
        )

        self.assertEqual(tool_calls, 1)
        self.assertEqual(result.turns, 5)
        self.assertTrue(result.verifier["fixed_verified"])
        self.assertTrue(result.success)
        self.assertEqual(result.reward, 1.0)

    def test_finalization_does_not_execute_extra_commands(self):
        read = ("<kubectl>kubectl get pods</kubectl>", "stop")
        result, prompts, tool_calls = self._episode_with_replies(
            [read, read, ("<done>FIXED</done>" + read[0], "stop"), ("<done>FIXED</done>", "stop")]
        )
        self.assertEqual(tool_calls, 2)
        self.assertEqual(prompts[2], [{"role": "user", "content": self.agent.FINALIZATION_PROMPT}])
        self.assertEqual(prompts[2], prompts[3])
        self.assertTrue(result.success)

    def test_manifest_is_sent_to_kubectl_as_stdin(self):
        document = {
            "apiVersion": "v1",
            "kind": "ConfigMap",
            "metadata": {"name": "web", "namespace": "prod-app"},
        }
        reply = f"<manifest>{json.dumps(document)}</manifest><kubectl>kubectl apply -f -</kubectl>"
        manifest = self.agent.parse_manifest_action(reply)
        with patch.object(
            self.agent.subprocess, "run",
            return_value=subprocess.CompletedProcess([], 0, "configured", ""),
        ) as run:
            code, _, _, _ = self.agent.run_kubectl_block("kubectl apply -f -", manifest=manifest)
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.args[0], ["kubectl", "apply", "-f", "-"])
        self.assertEqual(json.loads(run.call_args.kwargs["input"]), document)

    def test_repair_evidence_and_active_progress_are_bounded(self):
        messages = [
            {"role": "user" if i % 2 == 0 else "assistant", "content": str(i) * 1000}
            for i in range(10)
        ]
        with patch.dict(os.environ, {"HALO_CHAT_KEEP_MESSAGES": "4"}):
            shortened = self.agent.truncate_chat_messages(
                messages, memory="kubectl apply -> exit=1 claim is immutable"
            )
        self.assertIn("claim is immutable", shortened[0]["content"])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "active_episode.json"
            self.agent.write_episode_progress(path, "case_a", 5, "running_kubectl", messages)
            progress = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(progress["turn"], 5)
        self.assertEqual(progress["fault_family"], "case_a")
        self.assertEqual(len(progress["recent_messages"]), 4)
        self.assertTrue(all(len(item["content"]) <= 600 for item in progress["recent_messages"]))

    def test_repeated_tool_failure_warns_then_ends_unhealthy_case(self):
        commands = [
            "kubectl get pods -o invalid-format",
            "get pods   -o invalid-format",
            "kubectl get pods -o 'invalid-format'",
        ]
        diagnostic = "error: unsupported output format"
        replies = [(f"<kubectl>{command}</kubectl>", "stop") for command in commands]
        tool_results = [
            (1, "", f"$ kubectl {command}\n{diagnostic}", [command]) for command in commands
        ]

        result, prompts, tool_calls = self._episode_with_replies(
            replies, tool_results=tool_results, workload_healthy=False
        )

        self.assertEqual(tool_calls, 3)
        self.assertEqual(result.turns, 3)
        self.assertIn(diagnostic, prompts[2][-1]["content"])
        self.assertIn("choose a different diagnostic or repair action", prompts[2][-1]["content"])
        self.assertEqual(result.verifier["stop_reason"], "repeated_tool_failure")
        self.assertFalse(result.success)
        self.assertEqual(result.reward, 0.0)

    def test_unchanged_namespace_reads_are_capped_even_when_interleaved(self):
        query = "kubectl -n prod-app get deployment web-api -o jsonpath='{.status.readyReplicas}'"
        other = "kubectl get events"
        commands = [query, query, other, query]
        tool_results = [
            (0, "0" if command == query else "events", "", [command]) for command in commands
        ]
        result, prompts, calls = self._episode_with_replies(
            [(f"<kubectl>{command}</kubectl>", "stop") for command in commands],
            tool_results=tool_results, workload_healthy=False,
        )
        self.assertEqual(calls, 4)
        self.assertIn("same result 2 times", prompts[2][-1]["content"])
        self.assertEqual(result.verifier["stop_reason"], "repeated_unchanged_read")
        self.assertEqual(result.reward, 0.0)

    def test_repeated_exec_cat_counts_as_evidence_without_enabling_exec_batches(self):
        command = "kubectl -n prod-app exec web-api-pod -c web -- cat /etc/nginx/conf.d/default.conf"
        self.assertTrue(self.agent.is_exec_file_read(command))
        self.assertFalse(self.agent.is_exec_file_read(
            "kubectl exec web-api-pod -- sh -c 'cat /etc/nginx/nginx.conf; echo x >/tmp/file'"
        ))
        self.assertIsNotNone(self.agent.validate_kubectl_block(f"{command}\nkubectl get pods")[1])
        result, prompts, calls = self._episode_with_replies(
            [(f"<kubectl>{command}</kubectl>", "stop")] * 3,
            tool_results=[(0, "location / { return 200 'ok'; }", "", [command])] * 3,
            workload_healthy=False,
        )
        self.assertEqual(calls, 3)
        self.assertIn("which pod and port the Service routes to", prompts[2][-1]["content"])
        self.assertEqual(result.verifier["stop_reason"], "repeated_unchanged_read")
        self.assertEqual(result.reward, 0.0)

    def test_changed_read_results_reset_the_count(self):
        command = "kubectl -n prod-app get deployment web-api -o jsonpath='{.status.readyReplicas}'"
        read = (f"<kubectl>{command}</kubectl>", "stop")
        fixed = ("<done>FIXED</done>", "stop")
        result, _, calls = self._episode_with_replies(
            [read] * 8 + [fixed] * 2,
            tool_results=[(0, str(i // 2), "", [command]) for i in range(8)],
            workload_healthy=False,
        )
        self.assertEqual(calls, 8)
        self.assertEqual(result.verifier["false_fixed_claims"], 2)

    def test_equivalent_json_patch_failures_survive_intervening_reads(self):
        prefix = "kubectl -n prod-app patch deployment web-api --type=json -p "
        operations = [
            '[{"op":"replace","path":"/spec/replicas","value":1}]',
            '[ { "value": 1, "path": "/spec/replicas", "op": "replace" } ]',
        ]
        first, second = (f"{prefix}'{patch}'" for patch in operations)
        query = "kubectl --namespace=prod-app get deployment web-api"
        commands = [first, query, second, query, first]
        tool_results = [
            (0, "deployment", "", [command]) if command == query
            else (1, "", "patch rejected: invalid operation", [command])
            for command in commands
        ]
        result, prompts, calls = self._episode_with_replies(
            [(f"<kubectl>{command}</kubectl>", "stop") for command in commands],
            tool_results=tool_results, workload_healthy=False,
        )
        self.assertEqual(calls, 5)
        self.assertIn("same error again", prompts[3][-1]["content"])
        self.assertEqual(result.verifier["stop_reason"], "repeated_tool_failure")
        self.assertEqual(result.reward, 0.0)

    def test_successful_replacement_cycle_keeps_different_operations_distinct(self):
        prefix = "kubectl -n prod-app patch deployment web-api"
        first_payload = '[{"op":"replace","path":"/spec/template/spec/containers/0/env/1/valueFrom","value":null}]'
        second_payload = json.dumps([{
            "op": "replace", "path": "/spec/template/spec/containers/0/readinessProbe",
            "value": {"exec": {"command": ["sh", "-c", "test -f /shared/nginx.ready"]}},
        }])
        first = f"{prefix} --type=json -p '{first_payload}'"
        second = f"{prefix} --type json --patch '{second_payload}'"
        commands = [first, second] * 2 + [first]
        for command, payload in [(first, first_payload), (second, second_payload)]:
            tokens = self.agent.subcommand_tokens(command)
            self.assertEqual(tokens[-1], payload)
            self.assertIsNotNone(self.agent.accepted_replace_patch_key([command], 0))

        result, prompts, calls = self._episode_with_replies(
            [(f"<kubectl>{command}</kubectl>", "stop") for command in commands],
            tool_results=[(0, "deployment patched", "", [command]) for command in commands],
            workload_healthy=False,
        )
        self.assertEqual(calls, 5)
        self.assertIn("same JSON replacement 2 times", prompts[3][-1]["content"])
        self.assertEqual(result.verifier["stop_reason"], "repeated_accepted_patch")
        self.assertEqual(result.reward, 0.0)

    def test_rejected_patch_diagnostic_carries_into_the_next_read(self):
        prefix = "kubectl -n prod-app "
        first = prefix + "patch deployment web-api -p '{invalid'"
        second = prefix + "patch deployment web-api -p '{}'"
        read = prefix + "get deployment web-api -o yaml"
        commands = [first, read, second, read]
        tools = [
            (1, "", "error parsing patch: invalid JSON document", [first]),
            (0, "resourceVersion: 12", "", [read]),
            (1, "", "Deployment is invalid: field is immutable", [second]),
            (0, "resourceVersion: 13", "", [read]),
        ]
        result, prompts, calls = self._episode_with_replies(
            [(f"<kubectl>{command}</kubectl>", "stop") for command in commands]
            + [("<done>FIXED</done>", "stop")] * 2,
            tool_results=tools, workload_healthy=False,
        )
        self.assertEqual(calls, 4)
        self.assertIn("invalid JSON document", prompts[2][-1]["content"])
        self.assertIn("field is immutable", prompts[4][-1]["content"])
        self.assertNotIn("invalid JSON document", prompts[4][-1]["content"])
        self.assertEqual(result.reward, 0.0)

    def test_patch_parse_rejections_count_across_payloads_and_deployment_reads(self):
        first = "kubectl -n prod-app patch deployment web-api --type=json -p '[invalid'"
        second = "kubectl -n prod-app patch deployment web-api --type merge --patch='{invalid'"
        third = "kubectl -n prod-app patch deployment web-api -p '{bad'"
        read = "kubectl -n prod-app get deployment web-api -o yaml"
        commands = [first, read, second, read, third]
        tool_results = [
            (1, "", "error parsing patch: invalid JSON document", [first]),
            (0, "version: 1", "", [read]),
            (1, "", "error converting YAML to JSON: yaml: invalid syntax", [second]),
            (0, "version: 2", "", [read]),
            (1, "", "error parsing patch: unexpected end of JSON input", [third]),
        ]
        result, prompts, calls = self._episode_with_replies(
            [(f"<kubectl>{command}</kubectl>", "stop") for command in commands],
            tool_results=tool_results, workload_healthy=False,
        )
        self.assertEqual(calls, 5)
        self.assertIn("could not parse multiple patches for the same target", prompts[3][-1]["content"])
        self.assertEqual(result.verifier["stop_reason"], "repeated_tool_failure")
        self.assertEqual(result.reward, 0.0)

    def test_patch_parse_failures_keep_different_targets_and_semantic_errors_distinct(self):
        original = "kubectl patch deployment web-api -p '{invalid'"
        other = "kubectl patch deployment other -p '{invalid'"
        signature = self.agent.kubectl_failure_signature
        parser_error = "error parsing patch: invalid JSON document"
        self.assertNotEqual(signature([original], 1, "", parser_error), signature([other], 1, "", parser_error))
        self.assertNotEqual(
            signature([original], 1, "", parser_error),
            signature([original], 1, "", "Deployment.apps web-api is invalid: field is immutable"),
        )

    def test_successful_mutation_breaks_repeated_failure_streak(self):
        command = "kubectl get pods -o invalid-format"
        failed = (1, "", "error: unsupported output format", [command])
        success = (0, "scaled", "", ["kubectl scale deployment web-api --replicas=1"])
        replies = [
            (f"<kubectl>{command}</kubectl>", "stop"),
            (f"<kubectl>{command}</kubectl>", "stop"),
            ("<kubectl>kubectl scale deployment web-api --replicas=1</kubectl>", "stop"),
            (f"<kubectl>{command}</kubectl>", "stop"),
            (f"<kubectl>{command}</kubectl>", "stop"),
            ("<done>FIXED</done>", "stop"),
            ("<done>FIXED</done>", "stop"),
        ]
        result, _, tool_calls = self._episode_with_replies(
            replies, tool_results=[failed, failed, success, failed, failed], workload_healthy=False
        )

        self.assertEqual(tool_calls, 5)
        self.assertEqual(result.turns, 7)
        self.assertEqual(result.verifier["false_fixed_claims"], 2)
        self.assertNotIn("stop_reason", result.verifier)

    def test_changed_diagnostic_and_timeouts_do_not_match_a_tool_failure(self):
        commands = ["get pods"]
        signature = self.agent.kubectl_failure_signature
        self.assertNotEqual(
            signature(commands, 1, "", "pod not found"),
            signature(commands, 1, "", "forbidden"),
        )
        self.assertIsNone(signature(commands, 124, "", "kubectl command timed out"))

    def test_repeated_event_table_with_changing_ages_stops_the_read_loop(self):
        command = "kubectl -n prod-app get events --sort-by=.metadata.creationTimestamp"
        rows = [
            f"LAST SEEN{' ' * padding}TYPE  REASON    OBJECT          MESSAGE\n"
            f"{age}s{' ' * padding}Warning  BackOff  pod/web-api-1  "
            "Back-off restarting failed container bootstrap in pod web-api-1"
            for padding, age in [(3, 46), (4, 52), (2, 58), (3, 63), (4, 69)]
        ]
        result, prompts, calls = self._episode_with_replies(
            [(f"<kubectl>{command}</kubectl>", "stop")] * len(rows),
            tool_results=[(0, stdout, "", [command]) for stdout in rows],
            workload_healthy=False,
        )
        self.assertEqual(calls, 3)
        self.assertIn("previous logs", prompts[1][-1]["content"])
        self.assertIn("same result 2 times", prompts[2][-1]["content"])
        self.assertEqual(result.verifier["stop_reason"], "repeated_unchanged_read")
        self.assertNotEqual(
            self.agent.event_table_without_ages(rows[0]),
            self.agent.event_table_without_ages(rows[0].replace("BackOff", "FailedMount", 1)),
        )
        self.assertNotEqual(
            self.agent.event_table_without_ages(rows[0]),
            self.agent.event_table_without_ages(rows[0].replace("web-api-1", "web-api-2")),
        )

    def test_pod_event_ages_do_not_hide_the_same_backoff_result(self):
        command = "kubectl -n prod-app describe pod -l app=web-api,pod-template-hash=abc123"
        outputs = [
            "Name: web-api-pod\n"
            "Events:\n"
            f"  Type Reason Age{' ' * count}From Message\n"
            f"  ---- ------ ---{' ' * count}---- -------\n"
            f"  Warning  BackOff  {age}s (x{count} over 4m{age}s)  kubelet  "
            "Back-off restarting failed container bootstrap in pod web-api-pod\n"
            for age, count in [(11, 3), (19, 3), (25, 4), (36, 4), (42, 5)]
        ]
        result, prompts, calls = self._episode_with_replies(
            [(f"<kubectl>{command}</kubectl>", "stop")] * len(outputs),
            tool_results=[(0, out, "", [command]) for out in outputs],
            workload_healthy=False,
        )
        self.assertEqual(calls, 3)
        self.assertIn("repeated restarts for container bootstrap", prompts[1][-1]["content"])
        self.assertIn("kubectl logs --previous", prompts[1][-1]["content"])
        self.assertEqual(result.verifier["stop_reason"], "repeated_unchanged_read")
        self.assertNotEqual(
            self.agent.describe_output_without_event_ages(outputs[0]),
            self.agent.describe_output_without_event_ages(outputs[0].replace("BackOff", "FailedMount", 1)),
        )

    def test_empty_replacement_pod_lookup_directs_agent_to_controller_events(self):
        command = "kubectl -n prod-app describe pod -l app=web-api,pod-template-hash=abc123"
        no_resources = "No resources found in prod-app namespace."
        fixed = ("<done>FIXED</done>", "stop")
        result, prompts, calls = self._episode_with_replies(
            [(f"<kubectl>{command}</kubectl>", "stop"), fixed, fixed],
            tool_results=[(0, "", no_resources, [command])],
            workload_healthy=False,
        )
        self.assertEqual(calls, 1)
        self.assertIn("ReplicaSet conditions and events for FailedCreate", prompts[1][-1]["content"])
        self.assertIn("If those events report an admission error", prompts[1][-1]["content"])
        self.assertFalse(self.agent.empty_pod_lookup([command], "Name: web-api", ""))
        self.assertFalse(
            self.agent.empty_pod_lookup(["kubectl describe replicaset -l app=web-api"], "", no_resources)
        )
        self.assertEqual(result.reward, 0.0)

    def test_no_change_patch_does_not_reset_alternating_read_guard(self):
        read = (
            "kubectl -n prod-app get deployment web-api "
            "-o jsonpath={.spec.template.spec.containers[1].volumeMounts[1].mountPath}"
        )
        payload = json.dumps([{
            "op": "replace", "path": "/spec/template/spec/containers/1/volumeMounts/1",
            "value": {"name": "sidecar-conf", "mountPath": "/etc/nginx/sidecar", "readOnly": True},
        }])
        update = f"kubectl -n prod-app patch deployment web-api --type=json -p='{payload}'"
        commands = [read, update] * 2 + [read]
        result, prompts, calls = self._episode_with_replies(
            [(f"<kubectl>{command}</kubectl>", "stop") for command in commands],
            tool_results=[
                (0, "/etc/nginx/sidecar" if cmd == read else "deployment.apps/web-api patched (no change)", "", [cmd])
                for cmd in commands
            ],
            workload_healthy=False,
        )
        self.assertEqual(calls, 5)
        self.assertIn("mount name to find the volume source", prompts[1][-1]["content"])
        self.assertIn("this patch made no change", prompts[2][-1]["content"])
        self.assertIn("same result 2 times", prompts[3][-1]["content"])
        self.assertEqual(result.verifier["stop_reason"], "repeated_unchanged_read")
        self.assertEqual(result.reward, 0.0)

    def test_ready_pod_with_failing_http_gets_service_route_hint_for_port_reads(self):
        command = "kubectl -n prod-app get deployment web-api -o jsonpath={.spec.template.spec.containers[0].ports}"
        output = '[{"containerPort":80,"name":"http","protocol":"TCP"}]'
        result, prompts, calls = self._episode_with_replies(
            [(f"<kubectl>{command}</kubectl>", "stop")] * 3,
            tool_results=[(0, output, "", [command])] * 3,
            workload_healthy=False,
            pod_ready=True,
        )
        self.assertEqual(calls, 3)
        hint = prompts[2][-1]["content"]
        self.assertIn("kubectl -n prod-app get endpointslice -l kubernetes.io/service-name=web-api-svc", hint)
        self.assertIn("routed Pod and resolved port", hint)
        self.assertTrue(result.verifier["pod_ready"])
        self.assertFalse(result.verifier["http_200"])
        self.assertEqual(result.verifier["stop_reason"], "repeated_unchanged_read")

    def test_pod_template_reads_explain_live_container_status_and_count_aliases(self):
        prefix = "kubectl -n prod-app get deployment web-api"
        template = "jsonpath={.spec.template.spec.containers[*].name}"
        options = [f"-o {template}", f"-o={template}", f"--output '{template}'", f"--output='{template}'"]
        commands = [f"{prefix} {option}" for option in [*options, options[0]]]
        result, prompts, calls = self._episode_with_replies(
            [(f"<kubectl>{command}</kubectl>", "stop") for command in commands],
            tool_results=[(0, "web sidecar", "", [command]) for command in commands],
            workload_healthy=False,
        )
        self.assertEqual(calls, 3)
        self.assertIn("describes desired containers", prompts[1][-1]["content"])
        self.assertIn("status.containerStatuses", prompts[1][-1]["content"])
        self.assertIn("same result 2 times", prompts[2][-1]["content"])
        self.assertEqual(result.verifier["stop_reason"], "repeated_unchanged_read")
        self.assertEqual(result.reward, 0.0)

    def test_unquoted_jsonpath_separator_gets_actionable_error(self):
        command = (
            'kubectl -n prod-app get deployment web-api -o '
            'jsonpath={.spec.template.spec.containers[].name}{" "}{.spec.template.spec.containers[].readinessProbe}'
        )
        with patch.object(self.agent.subprocess, "run") as run:
            code, _, diagnostic = self.agent.run_kubectl(command)
        run.assert_not_called()
        self.assertEqual(code, 126)
        self.assertIn("Single-quote the entire JSONPath template or use -o yaml", diagnostic)

    def test_quoted_jsonpath_separator_reaches_kubectl(self):
        template = 'jsonpath={.metadata.name}{" { } "}{.metadata.uid}'
        command = f"kubectl -n prod-app get deployment web-api --output='{template}'"
        completed = subprocess.CompletedProcess([], 0, "web-api uid", "")
        with patch.object(self.agent.subprocess, "run", return_value=completed) as run:
            code, _, _ = self.agent.run_kubectl(command)
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.args[0][-1], f"--output={template}")

    def test_repeated_jsonpath_parse_errors_group_by_target_and_show_yaml_fallback(self):
        read = "kubectl -n prod-app get pods"
        prefix = "kubectl -n prod-app get deployment web-api"
        commands = [
            prefix + " -o 'jsonpath={.metadata[}'", read,
            prefix + " --output='jsonpath={.spec[{.status]}'", read,
            prefix + ' -o jsonpath={.metadata.uid}{" "}{.status}',
        ]
        tools = [
            (1, "", "error parsing jsonpath: bad operand", [commands[0]]),
            (0, "pod", "", [read]),
            (1, "", "error parsing jsonpath: invalid expression", [commands[2]]),
            (0, "pod", "", [read]),
            (126, "", "error parsing jsonpath: empty template action", [commands[4]]),
        ]
        result, prompts, calls = self._episode_with_replies(
            [(f"<kubectl>{command}</kubectl>", "stop") for command in commands],
            tool_results=tools, workload_healthy=False,
        )
        self.assertEqual(calls, 5)
        self.assertIn("use -o yaml", prompts[1][-1]["content"])
        self.assertEqual(result.verifier["stop_reason"], "repeated_tool_failure")
        self.assertEqual(result.reward, 0.0)

    def test_quoted_patch_is_split_into_direct_argv_without_shell(self):
        command = (
            "kubectl patch svc web-api-svc -n prod-app --type merge "
            """-p '{"spec": {"selector": {"app": "web-api"}}}'"""
        )
        tokens = self.agent.subcommand_tokens(command)
        patch_value = '{"spec": {"selector": {"app": "web-api"}}}'
        self.assertEqual(tokens[tokens.index("-p") + 1], patch_value)
        self.assertEqual(self.agent.validate_kubectl_block(command), ([command], None))

        completed = subprocess.CompletedProcess(
            ["kubectl", "patch"], 0, "patched", ""
        )
        with patch.object(self.agent.subprocess, "run", return_value=completed) as run:
            code, stdout, stderr = self.agent.run_kubectl(command)
        self.assertEqual((code, stdout, stderr), (0, "patched", ""))
        argv, kwargs = run.call_args
        self.assertEqual(argv[0][0:2], ["kubectl", "patch"])
        self.assertEqual(argv[0][argv[0].index("-p") + 1], patch_value)
        self.assertNotIn("shell", kwargs)
        self.assertGreater(kwargs["timeout"], 0)

    def test_quoted_separator_is_data_and_command_limits_remain(self):
        command = """kubectl patch cm x -p '{"data":{"note":"left && right"}}'"""
        self.assertEqual(self.agent.split_kubectl_commands(command), [command])

        three_readonly = "kubectl get pods\nkubectl get svc && kubectl describe deploy web-api"
        commands, error = self.agent.validate_kubectl_block(three_readonly)
        self.assertEqual(error, None)
        self.assertEqual(len(commands), 3)

        four_readonly = "get pods\nget svc\nget deploy\nget events"
        commands, error = self.agent.validate_kubectl_block(four_readonly)
        self.assertIsNone(commands)
        self.assertIn("too many commands", error)

        commands, error = self.agent.validate_kubectl_block("get pods && patch svc x -p '{}'")
        self.assertIsNone(commands)
        self.assertIn("only allowed", error)

    def test_malformed_quoting_is_rejected(self):
        commands, error = self.agent.validate_kubectl_block("patch svc x -p '{")
        self.assertIsNone(commands)
        self.assertIn("invalid command quoting", error)

    def test_kubectl_timeout_returns_tool_observation_and_deadline_is_honored(self):
        def timed_out(args, **kwargs):
            raise subprocess.TimeoutExpired(
                args, kwargs["timeout"], output=b"partial", stderr=b"still waiting"
            )

        with patch.object(self.agent.subprocess, "run", side_effect=timed_out):
            result = self.agent._run_kubectl_argv(["get", "pods"], timeout_s=1)
        self.assertEqual(result.returncode, 124)
        self.assertEqual(result.stdout, "partial")
        self.assertIn("timed out after 1s", result.stderr)

        with patch.object(self.agent.subprocess, "run") as run:
            code, _, error = self.agent.run_kubectl(
                "get pods", deadline=self.agent.time.time() - 1
            )
        self.assertEqual(code, 124)
        self.assertIn("deadline reached", error)
        run.assert_not_called()

    def test_fractional_remaining_deadline_is_not_rounded_up(self):
        completed = subprocess.CompletedProcess(["kubectl", "get"], 0, "", "")
        with (
            patch.object(self.agent.time, "time", return_value=10.0),
            patch.object(self.agent.subprocess, "run", return_value=completed) as run,
        ):
            self.agent._run_kubectl_argv(
                ["get", "pods"], timeout_s=2, deadline=10.05
            )
        timeout = run.call_args.kwargs["timeout"]
        self.assertGreater(timeout, 0)
        self.assertLess(timeout, 0.051)

    def test_suite_child_timeout_returns_zero_reward_and_stops_process(self):
        class TimedOutProcess:
            pid = 1032
            returncode = -15

            def __init__(self):
                self.communicate_calls = 0
                self.stopped = False

            def communicate(self, timeout=None):
                self.communicate_calls += 1
                if self.communicate_calls == 1:
                    raise subprocess.TimeoutExpired(["sandbox_agent"], timeout)
                return (
                    "HALO_WC_EPISODE=ep-timeout\nHALO_AGENT_TURN=1/150\n",
                    "",
                )

            def terminate(self):
                self.stopped = True

            def kill(self):
                self.stopped = True

        process = TimedOutProcess()
        calls = []

        # The explicit signature also guards against passing Popen-only-invalid kwargs.
        def fake_popen(
            argv, *, text, stdout, stderr, env, start_new_session
        ):
            calls.append(
                {
                    "argv": argv,
                    "text": text,
                    "stdout": stdout,
                    "stderr": stderr,
                    "env": env,
                    "start_new_session": start_new_session,
                }
            )
            return process

        patches = [
            patch.object(self.suite_runner.subprocess, "Popen", side_effect=fake_popen),
            patch.dict(
                self.suite_runner.os.environ,
                {
                    "HALO_AGENT_TIMEOUT_SECONDS": "1",
                    "HALO_EPISODE_WALL_SECONDS": "60",
                },
            ),
        ]
        if self.suite_runner.os.name == "posix":
            patches.append(
                patch.object(
                    self.suite_runner.os,
                    "killpg",
                    side_effect=lambda _pid, _sig: setattr(process, "stopped", True),
                )
            )
        with patches[0], patches[1]:
            if len(patches) == 3:
                with patches[2]:
                    result = self.suite_runner._run_agent(
                        fault="test", uid="uid", difficulty="easy", agent_mode="baseline"
                    )
            else:
                result = self.suite_runner._run_agent(
                    fault="test", uid="uid", difficulty="easy", agent_mode="baseline"
                )

        self.assertFalse(result["success"])
        self.assertEqual(result["reward"], 0.0)
        self.assertTrue(result["timeout"])
        self.assertEqual(result["turns"], 1)
        self.assertEqual(result["session_id"], "ep-timeout")
        self.assertTrue(process.stopped)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["start_new_session"], self.suite_runner.os.name == "posix")

    def test_suite_timeout_budget_is_finite_and_has_cleanup_margin(self):
        with patch.dict(
            self.suite_runner.os.environ,
            {"HALO_EPISODE_WALL_SECONDS": "120"},
            clear=True,
        ):
            self.assertEqual(self.suite_runner._agent_timeout_seconds(), 420.0)
        with patch.dict(
            self.suite_runner.os.environ,
            {"HALO_AGENT_TIMEOUT_SECONDS": "inf"},
            clear=True,
        ):
            self.assertEqual(self.suite_runner._agent_timeout_seconds(), 5100.0)


if __name__ == "__main__":
    unittest.main()
