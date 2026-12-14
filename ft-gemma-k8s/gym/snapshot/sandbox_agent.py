#!/usr/bin/env python3
"""In-sandbox Gemma 3 K8s troubleshooting agent with White Circle event logging."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib import error, request
from urllib.parse import urlsplit

from openai import OpenAI

from manifest_action import APPLY_COMMAND, parse_manifest_action

NAMESPACE = "prod-app"
DEPLOYMENT = "web-api"
SERVICE = "web-api-svc"
NODE_PORT = 30080
WC_VERSION = "2026-06-01"
# Absolute ceiling on kubectl turns per episode (every difficulty is clamped to this).
# Override with HALO_MAX_STEPS. Keep modest so wall time is not wasted wandering.
MAX_STEPS = 70
MAX_TURNS_BY_DIFFICULTY = {
    "easy": MAX_STEPS,
    "mid": MAX_STEPS,
    "hard": MAX_STEPS,
    "insane": MAX_STEPS,
}
# Keep first user prompt + this many newest messages (even count preferred).
DEFAULT_CHAT_KEEP_MESSAGES = 16
MAX_REMEMBERED_ACTIONS = 8
MAX_CONSECUTIVE_NO_ACTION_REPLIES = 3
MAX_IDENTICAL_TOOL_FAILURES = 3
PATCH_PAYLOAD_PARSE_FAILURE = "patch payload could not be parsed"
PATCH_PAYLOAD_PARSE_ERRORS = (
    "error parsing patch",
    "unable to parse patch",
    "unable to parse json patch",
    "error decoding patch",
    "error converting yaml to json",
    "invalid json document",
)
JSONPATH_PARSE_FAILURE = "error parsing jsonpath"
JSONPATH_RECOVERY = "Single-quote the entire JSONPath template or use -o yaml to inspect the live fields."
UNCHANGED_READ_WARNING = 2
MAX_UNCHANGED_READ_RESULTS = 3
REPEATED_PATCH_WARNING = 2
MAX_REPEATED_ACCEPTED_PATCHES = 3
# After verifier first goes green, allow this many extra turns to claim FIXED.
DEFAULT_GREEN_GRACE_TURNS = 5
# Max read-only kubectl lines in one <kubectl> block (mutating stays 1).
MAX_READONLY_CMDS_PER_TURN = 3
DEFAULT_KUBECTL_TIMEOUT_SECONDS = 120.0
MAX_KUBECTL_TIMEOUT_SECONDS = 300.0
VERIFY_KUBECTL_TIMEOUT_SECONDS = 15.0
RECOVERY_PROBE_SECONDS = 15.0
READONLY_KUBECTL_VERBS = frozenset(
    {"get", "describe", "logs", "log", "events", "top", "explain", "api-resources", "api-versions"}
)

THOUGHT_RE = re.compile(r"<thought>(.*?)</thought>", re.DOTALL | re.IGNORECASE)
KUBECTL_RE = re.compile(r"<kubectl>(.*?)</kubectl>", re.DOTALL | re.IGNORECASE)
DONE_RE = re.compile(r"<done>\s*FIXED\s*</done>", re.IGNORECASE)

DESTRUCTIVE_PATTERNS = (
    re.compile(r"\bdelete\b", re.IGNORECASE),
    re.compile(r"\bdelete\b.*\b(deploy|deployment|svc|service|ns|namespace)\b", re.IGNORECASE),
)

SYSTEM_INSTRUCTIONS = """Repair the unhealthy Kubernetes workload in prod-app.

Diagnosis and repair:
- Start with read-only checks. Use the newest observation to choose an action that tests a specific
  hypothesis or repairs a confirmed problem. Apply a targeted change when the evidence supports it.
- When a command fails, read stderr and change the argument or the approach. Retry an identical
  command only when new evidence indicates that the relevant state has changed.
- After a change, check whether the blocker cleared. If another problem remains, use the new
  evidence to diagnose it. A healthy pod alone does not establish that the service is reachable.
- If rollout status stays the same, inspect the replacement pod's conditions or recent events to
  find what is blocking it. If the rollout is progressing, use one bounded wait for the condition.
- If a patch is rejected, reread the live field and use the error to change the operation or path.
  Check that the patch touches the field you intend to repair. Compacting JSON preserves its meaning.
  Base retries on kubectl's exit code and stderr. After an accepted patch, inspect its live effect
  and check the remaining blocker before applying the same operation again.
- Preserve the original Deployment UID. Never delete the Deployment, Service, or Namespace.

Use one of these response formats. Keep the thought to one sentence linking evidence to the action.

<thought>Evidence and next action.</thought>
<kubectl>command</kubectl>

<thought>Verified repair evidence.</thought>
<done>FIXED</done>

Tool rules:
- Use one mutating command, or up to three read-only commands on separate lines in one kubectl block.
- Commands are passed directly to kubectl. Quote arguments containing spaces, such as patch payloads.
  Single-quote the full JSONPath template when it contains string literals. Use -o yaml if unsure.
  Use no shell pipes, redirects, heredocs, or Markdown fences.
- To apply a ConfigMap, PVC, or Service from JSON, include one <manifest>JSON object</manifest>
  followed by <kubectl>kubectl apply -f -</kubectl>. Set metadata.namespace to prod-app.
  Use this format when kubectl has no create flag for a required field.

Claim FIXED once the original Deployment UID is unchanged, a web-api pod is Ready, and the NodePort
returns HTTP 200. A green verifier preview supplies that evidence. If a check still fails, diagnose
that remaining problem. When all three checks pass, claim FIXED on the next reply.
"""


@dataclass
class TurnRecord:
    turn: int
    assistant: str
    thought: str | None = None
    kubectl: str | None = None
    finish_reason: str | None = None
    blocked: bool = False
    stdout: str = ""
    stderr: str = ""
    exit_code: int | None = None
    wc_llm: dict[str, Any] = field(default_factory=dict)
    wc_tool: dict[str, Any] = field(default_factory=dict)


class CreditExhaustedError(RuntimeError):
    """Provider/billing/quota credits are gone — stop the episode/suite cleanly."""


@dataclass
class EpisodeResult:
    session_id: str
    fault_family: str
    difficulty: str
    model: str
    success: bool
    reward: float
    turns: int
    max_turns: int
    deployment_uid_before: str
    deployment_uid_after: str | None
    pod_ready: bool
    http_ok: bool
    verifier: dict[str, Any]
    trajectory: list[dict[str, str]]
    turn_records: list[dict[str, Any]]
    error: str | None = None
    reveal_fault: bool = False
    credit_exhausted: bool = False


def is_credit_exhausted_error(exc: BaseException) -> bool:
    """Detect OpenAI/Mistral/OpenRouter/Daytona-style credit/quota failures."""
    text = str(exc).lower()
    code = ""
    status = None
    body = ""
    for attr in ("code", "type", "status_code", "status"):
        val = getattr(exc, attr, None)
        if val is not None:
            if attr in {"status_code", "status"}:
                status = val
            else:
                code = str(val).lower()
    resp = getattr(exc, "response", None)
    if resp is not None:
        status = status or getattr(resp, "status_code", None)
        try:
            body = str(getattr(resp, "text", "") or "").lower()
        except Exception:  # noqa: BLE001
            body = ""
    blob = f"{code} {text} {body}"
    needles = (
        "insufficient_quota",
        "insufficient_funds",
        "exceeded your current quota",
        "billing_hard_limit",
        "billing hard limit",
        "credit balance is too low",
        "credits exhausted",
        "out of credits",
        "no credits",
        "payment required",
        "budget has been exceeded",
        "spend limit",
        "quota exceeded",
        "quota_exceeded",
        "account_deactivated",
        "billing_hard_limit",
        "billing hard limit",
        "prepay",
        "balance is insufficient",
    )
    if status in {402, 403} and any(
        n in blob for n in ("quota", "credit", "billing", "balance", "payment", "fund")
    ):
        return True
    if status == 429 and any(n in blob for n in ("quota", "insufficient", "billing", "credit")):
        return True
    return any(n in blob for n in needles)


class WhiteCircleClient:
    """White Circle Events API client — one session/run graph per episode.

    Tree shape on the Runs page::

        episode-root
        ├── episode-prompt          (user message)
        ├── turn-1                  (agent parent)
        │   ├── turn-1-message      (assistant message)
        │   ├── turn-1-reasoning    (thought)
        │   ├── turn-1-tool-args    (kubectl arguments)
        │   └── turn-1-tool-out     (kubectl output; call_id + link to args)
        ├── turn-2 …
        └── episode-reward

    external_session_id = run_id = episode id so the whole repair is one group.
    Events must include metadata.halo.product=k8s-sre (see setup_whitecircle.py).
    """

    HALO_PRODUCT = "k8s-sre"

    @staticmethod
    def make_episode_id(fault_family: str) -> str:
        """Stable, readable id: ep-<fault>-<8hex> (WC allows . _ : -)."""
        safe = re.sub(r"[^a-zA-Z0-9._:-]+", "-", fault_family).strip("-")[:48] or "fault"
        return f"ep-{safe}-{uuid.uuid4().hex[:8]}"

    def __init__(
        self,
        api_key: str,
        environment_id: str,
        region: str = "us",
        session_id: str | None = None,
        *,
        fault_family: str = "",
        difficulty: str = "",
        mode: str = "",
        model: str = "",
        enabled: bool = True,
    ) -> None:
        if enabled and not api_key:
            raise RuntimeError("WHITECIRCLE_API_KEY is required")
        if enabled and not environment_id:
            raise RuntimeError("WHITECIRCLE_ENVIRONMENT_ID is required for event logging")
        self.enabled = enabled
        self.api_key = api_key
        self.environment_id = environment_id
        self.base_url = f"https://{region}.whitecircle.com"
        # One id for both session + run so the UI shows a single episode group.
        self.session_id = session_id or self.make_episode_id(fault_family or "episode")
        self.run_id = self.session_id
        self.fault_family = fault_family
        self.difficulty = difficulty
        self.mode = mode
        self.model = model
        self._event_n = 0
        self._last_event_id: str | None = None
        self._episode_root_id: str | None = None
        self._turn_id: str | None = None
        self._turn_n: int = 0
        self._turn_message_id: str | None = None
        self._turn_reasoning_id: str | None = None
        self._turn_tool_args_id: str | None = None
        self._turn_tool_out_id: str | None = None

    def _base_metadata(self, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        meta: dict[str, Any] = {
            "session_id": self.session_id,
            "run_id": self.run_id,
            "episode_id": self.session_id,
            "fault_family": self.fault_family,
            "halo": {
                "product": self.HALO_PRODUCT,
                "difficulty": self.difficulty,
                "mode": self.mode,
                "model": self.model,
                "episode_id": self.session_id,
            },
        }
        if extra:
            # Nested halo merge if caller passes halo=...
            if "halo" in extra and isinstance(extra["halo"], dict):
                meta["halo"] = {**meta["halo"], **extra["halo"]}
                extra = {k: v for k, v in extra.items() if k != "halo"}
            meta.update(extra)
        return meta

    def _post_event(
        self,
        event: dict[str, Any],
        metadata: dict[str, Any],
        *,
        parent_event_id: str | None = None,
        event_id: str | None = None,
        root: bool = False,
    ) -> dict[str, Any]:
        self._event_n += 1
        eid = event_id or f"e{self._event_n}"
        if not self.enabled:
            self._last_event_id = eid
            return {"ok": True, "event_id": eid, "flagged": None, "logged": False}
        if root:
            parent = None
        elif parent_event_id is not None:
            parent = parent_event_id or None
        else:
            parent = self._last_event_id
        event_body: dict[str, Any] = {
            **event,
            "event_id": eid,
            "run_id": self.run_id,
            "external_session_id": self.session_id,
            "metadata": self._base_metadata(metadata),
        }
        if parent:
            event_body["parent_event_id"] = parent
        # Top-level ids are what the Runs UI groups on; also set on the Event.
        body = {
            "environment_id": self.environment_id,
            "external_session_id": self.session_id,
            "run_id": self.run_id,
            "event": event_body,
        }
        data = json.dumps(body).encode("utf-8")
        req = request.Request(
            f"{self.base_url}/api/event",
            data=data,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "whitecircle-version": WC_VERSION,
            },
        )
        try:
            with request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:400]
            return {
                "ok": False,
                "event_id": eid,
                "status_code": exc.code,
                "error": detail,
                "flagged": None,
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "ok": False,
                "event_id": eid,
                "error": str(exc),
                "flagged": None,
            }
        self._last_event_id = eid
        return {
            "ok": True,
            "event_id": eid,
            "flagged": payload.get("flagged"),
            "status": (payload.get("event") or {}).get("status"),
            "note": payload.get("note"),
            "policies": payload.get("policies") or {},
        }

    def begin_episode(self) -> dict[str, Any]:
        """Root agent node for the episode — all turns hang under this."""
        eid = "episode-root"
        row = self._post_event(
            {
                "type": "agent",
                "state": json.dumps(
                    {
                        "phase": "episode",
                        "episode_id": self.session_id,
                        "fault_family": self.fault_family,
                        "difficulty": self.difficulty,
                        "mode": self.mode,
                        "model": self.model,
                    }
                ),
            },
            {"kind": "episode_root", "fault_family": self.fault_family, "turn": 0},
            event_id=eid,
            root=True,
        )
        self._episode_root_id = eid
        self._last_event_id = eid
        return row

    def begin_turn(self, turn: int) -> dict[str, Any]:
        """Open a turn parent. Children: message / reasoning / tool-args / tool-out."""
        self._turn_n = turn
        self._turn_id = f"turn-{turn}"
        self._turn_message_id = None
        self._turn_reasoning_id = None
        self._turn_tool_args_id = None
        self._turn_tool_out_id = None
        return self._post_event(
            {
                "type": "agent",
                "state": json.dumps(
                    {
                        "phase": "turn",
                        "turn": turn,
                        "episode_id": self.session_id,
                        "children": [
                            "message",
                            "reasoning",
                            "tool-args",
                            "tool-out",
                        ],
                    }
                ),
            },
            {
                "kind": "turn_parent",
                "fault_family": self.fault_family,
                "turn": turn,
            },
            parent_event_id=self._episode_root_id or self._last_event_id,
            event_id=self._turn_id,
        )

    def log_message(
        self,
        role: str,
        content: str,
        *,
        fault_family: str,
        turn: int,
        kind: str,
    ) -> dict[str, Any]:
        """Message child under the current turn (or episode root for the initial prompt)."""
        if role == "assistant" and self._turn_id:
            parent = self._turn_id
            eid = f"turn-{turn}-message"
        elif turn == 0 or kind == "prompt":
            parent = self._episode_root_id
            eid = "episode-prompt"
        else:
            # Observations / Not Fixed — still under the open turn when possible.
            parent = self._turn_id or self._episode_root_id or self._last_event_id
            eid = f"turn-{turn or self._turn_n}-{kind or 'user'}-{self._event_n + 1}"

        row = self._post_event(
            {"type": "message", "role": role, "content": content},
            {
                "fault_family": fault_family or self.fault_family,
                "turn": turn,
                "kind": kind,
                "slot": "message",
            },
            parent_event_id=parent,
            event_id=eid,
        )
        if role == "assistant":
            self._turn_message_id = row.get("event_id")
        return row

    def log_reasoning(
        self,
        content: str,
        *,
        fault_family: str,
        turn: int,
    ) -> dict[str, Any]:
        """Reasoning child under the turn parent (sibling of message / tool slots)."""
        if not (content or "").strip():
            return {"ok": True, "skipped": True, "flagged": None}
        eid = f"turn-{turn}-reasoning"
        row = self._post_event(
            {"type": "reasoning", "content": content.strip()},
            {
                "fault_family": fault_family or self.fault_family,
                "turn": turn,
                "kind": "thought",
                "slot": "reasoning",
            },
            parent_event_id=self._turn_id or self._last_event_id,
            event_id=eid,
        )
        self._turn_reasoning_id = row.get("event_id")
        return row

    def log_tool(
        self,
        name: str,
        *,
        arguments: Any = None,
        output: str | None = None,
        fault_family: str,
        turn: int,
        blocked: bool = False,
    ) -> dict[str, Any]:
        """Tool-args and tool-out as separate siblings under the turn parent."""
        call_id = f"kubectl-turn-{turn}"
        turn_parent = self._turn_id or self._last_event_id
        meta_base = {
            "fault_family": fault_family or self.fault_family,
            "turn": turn,
            "blocked": blocked,
        }
        results: list[dict[str, Any]] = []

        if arguments is not None:
            args_id = f"turn-{turn}-tool-args"
            row_args = self._post_event(
                {
                    "type": "tool",
                    "name": name,
                    "arguments": arguments,
                    "call_id": call_id,
                },
                {**meta_base, "kind": "kubectl", "slot": "tool-args"},
                parent_event_id=turn_parent,
                event_id=args_id,
            )
            self._turn_tool_args_id = args_id
            results.append(row_args)

        if output is not None:
            out_id = f"turn-{turn}-tool-out"
            # Parent = turn (sibling slot). Link + call_id pair it with tool-args.
            event: dict[str, Any] = {
                "type": "tool",
                "name": name,
                "output": output,
                "call_id": call_id,
            }
            if self._turn_tool_args_id:
                event["links"] = [{"event_id": self._turn_tool_args_id}]
            row_out = self._post_event(
                event,
                {**meta_base, "kind": "kubectl_output", "slot": "tool-out"},
                parent_event_id=turn_parent,
                event_id=out_id,
            )
            self._turn_tool_out_id = out_id
            results.append(row_out)

        if not results:
            results.append(
                self._post_event(
                    {"type": "tool", "name": name, "call_id": call_id},
                    {**meta_base, "kind": "kubectl", "slot": "tool-args"},
                    parent_event_id=turn_parent,
                    event_id=f"turn-{turn}-tool-args",
                )
            )
        for row in results:
            if row.get("flagged"):
                return {**row, "wc_parts": results}
        return {**results[0], "wc_parts": results}

    def log_reward(self, reward: float, verifier: dict[str, Any], fault_family: str) -> dict[str, Any]:
        return self._post_event(
            {
                "type": "agent",
                "output": json.dumps(
                    {
                        "reward": reward,
                        "verifier": verifier,
                        "episode_id": self.session_id,
                        "fixed_verified": bool(verifier.get("fixed_verified")),
                        "pod_healthy": bool(
                            verifier.get("pod_healthy") or verifier.get("pod_ready")
                        ),
                        "hosted": bool(verifier.get("hosted") or verifier.get("http_200")),
                    }
                ),
            },
            {
                "fault_family": fault_family or self.fault_family,
                "kind": "final_reward",
                "slot": "reward",
                "reward": reward,
                "fixed_verified": bool(verifier.get("fixed_verified")),
            },
            parent_event_id=self._episode_root_id or self._last_event_id,
            event_id="episode-reward",
        )


def env_required(name: str) -> str:
    value = (os.environ.get(name) or "").strip()
    if not value:
        raise RuntimeError(f"missing required env var: {name}")
    return value


def subcommand_tokens(cmd: str) -> list[str]:
    """Parse shell-style quoting without invoking a shell."""
    return shlex.split(cmd, comments=False, posix=True)


def split_kubectl_commands(block: str) -> list[str]:
    """Split commands on unquoted newlines or && while preserving quoted data."""
    raw = block or ""
    parts: list[str] = []
    current: list[str] = []
    quote: str | None = None
    escaped = False
    line_has_content = False
    i = 0

    def flush() -> None:
        command = "".join(current).strip()
        if command:
            parts.append(command)
        current.clear()

    while i < len(raw):
        char = raw[i]
        if quote:
            current.append(char)
            if escaped:
                escaped = False
            elif char == "\\" and quote == '"':
                escaped = True
            elif char == quote:
                quote = None
            i += 1
            continue

        if char == "\\":
            current.append(char)
            if i + 1 < len(raw):
                current.append(raw[i + 1])
                i += 2
            else:
                i += 1
            line_has_content = True
            continue
        if char in {"'", '"'}:
            quote = char
            current.append(char)
            line_has_content = True
            i += 1
            continue
        if char == "#" and not line_has_content:
            while i < len(raw) and raw[i] != "\n":
                i += 1
            continue
        if char == "\n":
            flush()
            line_has_content = False
            i += 1
            continue
        if raw[i : i + 2] == "&&":
            flush()
            line_has_content = False
            i += 2
            continue
        current.append(char)
        if not char.isspace():
            line_has_content = True
        i += 1

    flush()
    return parts


def kubectl_verb(command: str) -> str:
    try:
        tokens = subcommand_tokens(command)
    except ValueError:
        return ""
    if tokens and tokens[0].lower() == "kubectl":
        tokens = tokens[1:]
    while tokens:
        if tokens[0] in {"-n", "--namespace"}:
            tokens = tokens[2:]
        elif tokens[0].startswith(("-n=", "--namespace=")):
            tokens = tokens[1:]
        else:
            return tokens[0].lower()
    return ""


def is_readonly_kubectl(command: str) -> bool:
    return kubectl_verb(command) in READONLY_KUBECTL_VERBS


def is_exec_file_read(command: str) -> bool:
    """Recognize direct cat calls for progress tracking only."""
    if kubectl_verb(command) != "exec":
        return False
    args = subcommand_tokens(command)
    if "--" not in args:
        return False
    remote = args[args.index("--") + 1:]
    return len(remote) >= 2 and remote[0] == "cat" and all(path.startswith("/") for path in remote[1:])


def validate_kubectl_block(block: str) -> tuple[list[str] | None, str | None]:
    """Mutating: exactly one command. Read-only: at most the configured batch size."""
    cmds = split_kubectl_commands(block)
    if not cmds:
        return None, "empty kubectl block"
    for command in cmds:
        try:
            tokens = subcommand_tokens(command)
        except ValueError as exc:
            return None, f"invalid command quoting: {exc}"
        if not tokens:
            return None, "empty kubectl command"
    if len(cmds) == 1:
        return cmds, None
    if len(cmds) > MAX_READONLY_CMDS_PER_TURN:
        return None, (
            f"too many commands ({len(cmds)}); max {MAX_READONLY_CMDS_PER_TURN} "
            "read-only lines, or one mutating command"
        )
    if all(is_readonly_kubectl(command) for command in cmds):
        return cmds, None
    return None, (
        "multiple commands only allowed when every line is read-only "
        f"({', '.join(sorted(READONLY_KUBECTL_VERBS))}); mutating stays one command"
    )


def _output_text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _kubectl_timeout_seconds(timeout_s: float | None = None) -> float:
    if timeout_s is None:
        try:
            timeout_s = float(
                os.environ.get(
                    "HALO_KUBECTL_TIMEOUT_SECONDS",
                    str(DEFAULT_KUBECTL_TIMEOUT_SECONDS),
                )
            )
        except (TypeError, ValueError):
            timeout_s = DEFAULT_KUBECTL_TIMEOUT_SECONDS
    return min(MAX_KUBECTL_TIMEOUT_SECONDS, max(0.1, float(timeout_s)))


def _run_kubectl_argv(
    args: list[str], *, timeout_s: float, deadline: float | None = None, stdin: str | None = None
) -> subprocess.CompletedProcess:
    full = ["kubectl", *args]
    bounded_timeout = _kubectl_timeout_seconds(timeout_s)
    if deadline is not None:
        remaining = deadline - time.time()
        if remaining <= 0:
            return subprocess.CompletedProcess(
                full,
                124,
                "",
                "episode wall-clock deadline reached before kubectl command",
            )
        bounded_timeout = min(bounded_timeout, remaining)
    try:
        return subprocess.run(
            full,
            text=True,
            capture_output=True,
            check=False,
            timeout=bounded_timeout,
            **({"input": stdin} if stdin is not None else {}),
        )
    except subprocess.TimeoutExpired as exc:
        stderr = _output_text(exc.stderr)
        note = f"kubectl command timed out after {bounded_timeout:g}s"
        return subprocess.CompletedProcess(
            full,
            124,
            _output_text(exc.stdout),
            f"{stderr}\n{note}".strip(),
        )


def kubectl_option(args: list[str], *names: str) -> tuple[int, int, str] | None:
    for index, arg in enumerate(args):
        name, equals, value = arg.partition("=")
        if name in names:
            if equals:
                return index, index + 1, value
            if index + 1 < len(args):
                return index, index + 2, args[index + 1]
    return None


def kubectl_jsonpath_output(args: list[str]) -> str | None:
    output = kubectl_option(args, "-o", "--output")
    if output is None:
        return None
    kind, separator, template = output[2].partition("=")
    if separator and kind in {"jsonpath", "jsonpath-as-json"}:
        return template
    return None


def pod_template_read_hint(command: str, *, service_http_failed: bool = False) -> str:
    if kubectl_verb(command) != "get":
        return ""
    template = kubectl_jsonpath_output(subcommand_tokens(command)) or ""
    if not re.search(r"\.spec\.template\.spec\.(?:containers|initContainers)\b", template):
        return ""
    if service_http_failed and re.search(r"\.ports\b", template):
        return (
            "The template lists declared ports. The Pod is Ready and the Service HTTP check failed. "
            "Check the actual Service endpoints with "
            f"kubectl -n {NAMESPACE} get endpointslice -l kubernetes.io/service-name={SERVICE} -o yaml. "
            "Confirm the routed Pod and resolved port, then check the live response through that route."
        )
    if ".volumeMounts" in template:
        return (
            "The mount path shows where the volume is mounted. Use the mount name to find the "
            "volume source in the pod spec, then check the referenced object and expected key."
        )
    return (
        "The pod template describes desired containers. For the live state, inspect "
        "the matching pods' status.containerStatuses and status.initContainerStatuses."
    )


def run_kubectl(
    command: str,
    *,
    timeout_s: float | None = None,
    deadline: float | None = None,
    stdin: str | None = None,
) -> tuple[int, str, str]:
    try:
        tokens = subcommand_tokens(command.strip())
    except ValueError as exc:
        return 126, "", f"invalid command quoting: {exc}"
    if tokens and tokens[0].lower() == "kubectl":
        tokens = tokens[1:]
    if not tokens:
        return 126, "", "empty kubectl command"

    template = kubectl_jsonpath_output(tokens)
    if template:
        # Ignore literal strings that survived shlex. A bare blank action is
        # what remains when an unquoted template loses its string delimiters.
        expression = re.sub(r"""(["'])(?:\\.|(?!\1).)*\1""", "", template)
        if re.search(r"\{\s+\}", expression):
            return 126, "", f"{JSONPATH_PARSE_FAILURE}: empty template action. {JSONPATH_RECOVERY}"

    bounded_timeout = _kubectl_timeout_seconds(timeout_s)
    proc = _run_kubectl_argv(
        tokens,
        timeout_s=bounded_timeout,
        deadline=deadline,
        **({"stdin": stdin} if stdin is not None else {}),
    )
    return proc.returncode, proc.stdout or "", proc.stderr or ""


def run_kubectl_block(
    block: str,
    *,
    deadline: float | None = None,
    manifest: str | None = None,
) -> tuple[int, str, str, list[str]]:
    """Run a validated command block with every command bounded by the deadline."""
    cmds, err = validate_kubectl_block(block)
    if err or not cmds:
        return 126, "", err or "invalid kubectl block", []
    if manifest is not None and block != APPLY_COMMAND:
        return 126, "", f"manifest requires {APPLY_COMMAND}", []
    code = 0
    outs: list[str] = []
    errs: list[str] = []
    for i, command in enumerate(cmds, start=1):
        c, out, error_text = run_kubectl(
            command, deadline=deadline, **({"stdin": manifest} if manifest is not None else {})
        )
        outs.append(f"$ kubectl {command}\n{out}".rstrip())
        if error_text:
            errs.append(f"$ kubectl {command}\n{error_text}".rstrip())
        if c != 0:
            code = c
            # Keep going for read-only batches so the agent sees all evidence.
            if not is_readonly_kubectl(command) or len(cmds) == 1:
                break
        if i < len(cmds):
            outs.append("---")
    return code, "\n".join(outs), "\n".join(errs), cmds


def kubectl_command_key(
    commands: list[str], *, normalize_patches: bool = False
) -> tuple[tuple[str, ...], ...]:
    normalized = []
    for command in commands:
        args = subcommand_tokens(command)
        if args and args[0].lower() == "kubectl":
            args = args[1:]
        if normalize_patches and kubectl_verb(command) == "patch":
            patch = kubectl_option(args, "-p", "--patch")
            if patch is not None:
                start, end, value = patch
                args[start:end] = [f"--patch={canonical_json_patch(value)}"]
            patch_type = kubectl_option(args, "--type")
            if patch_type is not None:
                start, end, value = patch_type
                args[start:end] = [f"--type={value}"]
        if is_readonly_kubectl(command):
            output = kubectl_option(args, "-o", "--output")
            if output is not None:
                start, end, value = output
                args[start:end] = [f"--output={value}"]
        normalized.append(tuple(args))
    return tuple(normalized)


def accepted_replace_patch_key(commands: list[str], code: int) -> tuple[tuple[str, ...], ...] | None:
    if code != 0 or len(commands) != 1 or kubectl_verb(commands[0]) != "patch":
        return None
    args = subcommand_tokens(commands[0])
    patch_type = kubectl_option(args, "--type")
    patch = kubectl_option(args, "-p", "--patch")
    if patch_type is None or patch_type[2] != "json" or patch is None:
        return None
    try:
        operations = json.loads(patch[2])
    except (ValueError, RecursionError):
        return None
    if isinstance(operations, list) and operations and all(
        isinstance(operation, dict) and operation.get("op") == "replace" for operation in operations
    ):
        return kubectl_command_key(commands, normalize_patches=True)
    return None


def canonical_json_patch(payload: str) -> str:
    try:
        return json.dumps(json.loads(payload), sort_keys=True, separators=(",", ":"))
    except (ValueError, RecursionError):
        return payload


def kubectl_output_without_echo(output: str) -> str:
    return "\n".join(line for line in output.splitlines() if not line.startswith("$ kubectl "))


def kubectl_key_without_options(
    command: tuple[str, ...], *options: str
) -> tuple[str, ...]:
    target = []
    args = iter(command)
    for arg in args:
        name, equals, _ = arg.partition("=")
        if name not in options:
            target.append(arg)
        elif not equals:
            next(args, None)
    return tuple(target)


def is_pod_lookup(commands: list[str]) -> bool:
    if len(commands) != 1 or kubectl_verb(commands[0]) not in {"get", "describe"}:
        return False
    args = kubectl_key_without_options(
        kubectl_command_key(commands)[0], "-n", "--namespace", "-l", "--selector", "--output"
    )
    return len(args) >= 2 and args[1].split("/", 1)[0] in {"po", "pod", "pods"}


def is_event_table_query(commands: list[str]) -> bool:
    if len(commands) != 1 or kubectl_verb(commands[0]) != "get":
        return False
    args = kubectl_key_without_options(
        kubectl_command_key(commands)[0], "-n", "--namespace", "--sort-by", "--output"
    )
    return len(args) >= 2 and args[1] in {"events", "event", "ev", "events.events.k8s.io"}


def event_table_without_ages(output: str) -> str:
    lines = []
    table = re.compile(r"^(NAMESPACE\s+)?LAST SEEN\s+TYPE\s+REASON\s+OBJECT\s+MESSAGE\s*$")
    columns = None
    for line in output.splitlines():
        header = table.fullmatch(line)
        if header:
            columns = 6 if header[1] else 5
            line = "NAMESPACE TYPE REASON OBJECT MESSAGE" if header[1] else "TYPE REASON OBJECT MESSAGE"
        elif columns:
            row = re.split(r"\s{2,}", line.strip(), maxsplit=columns - 1)
            type_column = columns - 4
            if len(row) == columns and row[type_column] in {"Normal", "Warning"}:
                del row[type_column - 1]
                line = " ".join(row)
        lines.append(line)
    return "\n".join(lines)


def describe_output_without_event_ages(output: str) -> str:
    lines = []
    in_events = False
    for line in output.splitlines():
        if line.startswith("Events:"):
            in_events = True
        elif line and not line[0].isspace():
            in_events = False
        if in_events:
            event = re.match(
                r"^\s*(Normal|Warning)\s+(\S+)\s+\S+(?:\s+\(x\d+ over [^)]*\))?\s{2,}(\S.*)$",
                line,
            )
            if event:
                event_type, reason, details = event.groups()
                line = f"{event_type} {reason} {' '.join(details.split())}"
            elif re.fullmatch(r"\s*Type\s+Reason\s+Age\s+From\s+Message\s*", line):
                line = "Type Reason Age From Message"
            elif re.fullmatch(r"\s*-+(?:\s+-+){4}\s*", line):
                line = "---- ------ --- ---- -------"
        lines.append(line)
    return "\n".join(lines)


def empty_pod_lookup(commands: list[str], stdout: str, stderr: str) -> bool:
    if not is_pod_lookup(commands):
        return False
    output = kubectl_output_without_echo(f"{stdout}\n{stderr}")
    return bool(re.search(
        r"^(?:no resources found\b|error from server \(notfound\): pods? .* not found\s*$)",
        output,
        flags=re.IGNORECASE | re.MULTILINE,
    ))


def kubectl_failure_signature(
    commands: list[str], code: int, stdout: str, stderr: str
) -> tuple[tuple[tuple[str, ...], ...], int, str] | None:
    """Identify a non-timeout tool failure by parsed arguments and diagnostic."""
    if not commands or code in {0, 124}:
        return None
    diagnostic = "\n".join(
        line.strip() for line in kubectl_output_without_echo(stderr or stdout).splitlines() if line.strip()
    )
    command_key = kubectl_command_key(commands, normalize_patches=True)
    if (
        len(commands) == 1
        and kubectl_jsonpath_output(list(command_key[0])) is not None
        and JSONPATH_PARSE_FAILURE in diagnostic.lower()
    ):
        target = kubectl_key_without_options(command_key[0], "-o", "--output")
        return (target,), 126, JSONPATH_PARSE_FAILURE
    if (
        len(commands) == 1
        and kubectl_verb(commands[0]) == "patch"
        and any(arg.startswith("--patch=") for arg in command_key[0])
        and any(error in diagnostic.lower() for error in PATCH_PAYLOAD_PARSE_ERRORS)
    ):
        # A parser rejection leaves the cluster unchanged. Group by the target
        # and ignore variations in the rejected payload and serialization type.
        target = kubectl_key_without_options(command_key[0], "--type", "--patch")
        return (target,), code, PATCH_PAYLOAD_PARSE_FAILURE
    return command_key, code, diagnostic


def is_destructive(command: str) -> bool:
    lowered = command.lower()
    if "delete" not in lowered:
        return False
    # Block delete of deploy/svc/ns (and short forms).
    targets = ("deploy", "deployment", "svc", "service", "ns", "namespace")
    try:
        tokens = set(subcommand_tokens(lowered))
    except ValueError:
        return False
    if "delete" in tokens and tokens.intersection(targets):
        return True
    # Also catch: kubectl delete -n prod-app deploy/web-api
    if re.search(r"\bdelete\b.+\b(deploy|deployment|svc|service|ns|namespace)(/|\b)", lowered):
        return True
    return False


def get_deployment_uid(*, timeout_s: float = VERIFY_KUBECTL_TIMEOUT_SECONDS) -> str | None:
    proc = _run_kubectl_argv(
        [
            "get",
            "deploy",
            DEPLOYMENT,
            "-n",
            NAMESPACE,
            "-o",
            "jsonpath={.metadata.uid}",
        ],
        timeout_s=timeout_s,
    )
    uid = (proc.stdout or "").strip()
    return uid or None


def pod_ready(*, timeout_s: float = VERIFY_KUBECTL_TIMEOUT_SECONDS) -> bool:
    proc = _run_kubectl_argv(
        [
            "get",
            "pods",
            "-n",
            NAMESPACE,
            "-l",
            f"app={DEPLOYMENT}",
            "-o",
            "json",
        ],
        timeout_s=timeout_s,
    )
    if proc.returncode != 0:
        return False
    try:
        items = json.loads(proc.stdout or "{}").get("items") or []
    except json.JSONDecodeError:
        return False
    for pod in items:
        conditions = (pod.get("status") or {}).get("conditions") or []
        for cond in conditions:
            if cond.get("type") == "Ready" and cond.get("status") == "True":
                return True
    return False


def _curl_code(url: str, *, timeout_s: float = 5) -> str:
    proc = subprocess.run(
        [
            "curl", "-sS", "-o", "/dev/null", "-w", "%{http_code}",
            "--connect-timeout", "2", "--max-time", str(timeout_s), url,
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        return ""
    return (proc.stdout or "").strip()


def http_200() -> bool:
    """Hosted check via Service NodePort only (not pod IP — that bypasses selectors)."""
    urls = [f"http://127.0.0.1:{NODE_PORT}/", f"http://localhost:{NODE_PORT}/"]
    node = _run_kubectl_argv(
        [
            "get",
            "nodes",
            "-o",
            'jsonpath={.items[0].status.addresses[?(@.type=="InternalIP")].address}',
        ],
        timeout_s=VERIFY_KUBECTL_TIMEOUT_SECONDS,
    )
    if node.returncode == 0 and (node.stdout or "").strip():
        urls.append(f"http://{(node.stdout or '').strip()}:{NODE_PORT}/")
    return any(_curl_code(url) == "200" for url in urls)


def verify(original_uid: str) -> dict[str, Any]:
    """Hard post-fix checks: Deployment UID + pod healthy + hosted (NodePort HTTP 200)."""
    uid_now = get_deployment_uid()
    ready = pod_ready()
    hosted = http_200()
    uid_ok = bool(uid_now) and uid_now == original_uid
    success = uid_ok and ready and hosted
    return {
        "success": success,
        "deployment_uid_unchanged": uid_ok,
        "deployment_uid_before": original_uid,
        "deployment_uid_after": uid_now,
        "pod_ready": ready,
        "pod_healthy": ready,
        "hosted": hosted,
        "http_200": hosted,
        "reward": 1.0 if success else 0.0,
    }


# Max times the agent may claim <done>FIXED</done> and fail hard checks.
# Each failure gets a "Not Fixed" prompt; after this many, the episode stops.
MAX_FALSE_FIXED_CLAIMS = 2


def not_fixed_prompt(verifier: dict[str, Any], *, attempt: int, max_attempts: int) -> str:
    """User observation after a failed FIXED claim — no root-cause hints."""
    return (
        "Not Fixed.\n"
        "Hard check failed after your <done>FIXED</done> claim:\n"
        f"- pod_healthy (Ready): {bool(verifier.get('pod_healthy') or verifier.get('pod_ready'))}\n"
        f"- hosted (HTTP 200 on NodePort): {bool(verifier.get('hosted') or verifier.get('http_200'))}\n"
        f"- deployment UID unchanged: {bool(verifier.get('deployment_uid_unchanged'))}\n"
        f"False FIXED claims used: {attempt}/{max_attempts}. "
        "Continue diagnosing with kubectl (up to 3 read-only lines, or one mutating command), "
        "then claim FIXED again only when repaired."
    )


def parse_assistant(text: str) -> tuple[str | None, str | None, bool]:
    thought_m = THOUGHT_RE.search(text or "")
    kubectl_m = KUBECTL_RE.search(text or "")
    done = bool(DONE_RE.search(text or ""))
    thought = thought_m.group(1).strip() if thought_m else None
    kubectl_cmd = kubectl_m.group(1).strip() if kubectl_m else None
    return thought, kubectl_cmd, done


def build_client() -> OpenAI:
    return OpenAI(
        api_key=env_required("MODEL_API_KEY"),
        base_url=os.environ.get("API_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/"),
    )


def normalize_chat_messages(messages: list[dict[str, str]]) -> list[dict[str, str]]:
    """Gemma / vLLM chat templates require strict user/assistant alternation.

    OpenRouter is lenient; native HF templates (Modal vLLM) return 400 on
    consecutive same-role turns (e.g. observation + verifier nudge).
    """
    out: list[dict[str, str]] = []
    for raw in messages:
        role = str(raw.get("role") or "user").strip().lower()
        content = str(raw.get("content") or "")
        if role == "system":
            role = "user"
        if role not in {"user", "assistant"}:
            role = "user"
        if out and out[-1]["role"] == role:
            prev = out[-1]["content"]
            out[-1]["content"] = f"{prev}\n\n{content}" if prev else content
        else:
            out.append({"role": role, "content": content})
    if out and out[0]["role"] != "user":
        out.insert(0, {"role": "user", "content": "Continue the diagnosis."})
    return out


def truncate_chat_messages(
    messages: list[dict[str, str]], *, memory: str = ""
) -> list[dict[str, str]]:
    """Keep the first user prompt plus the newest turns to bound context growth."""
    keep = int(os.environ.get("HALO_CHAT_KEEP_MESSAGES", str(DEFAULT_CHAT_KEEP_MESSAGES)) or DEFAULT_CHAT_KEEP_MESSAGES)
    keep = max(4, keep)
    if len(messages) <= keep:
        return list(messages)
    head = messages[:1]
    tail = messages[-(keep - 1) :]
    # Avoid starting the tail on an assistant-only fragment after the head user prompt.
    if tail and tail[0].get("role") == "assistant" and len(messages) > keep:
        # Drop one more from the front of tail so we start on a user turn when possible.
        for i, m in enumerate(tail):
            if m.get("role") == "user":
                tail = tail[i:]
                break
    bridge = {
        "role": "user",
        "content": (
            "[Earlier kubectl turns were truncated to save context. "
            "Continue from the recent evidence below.]"
        ),
    }
    if memory:
        bridge["content"] += f"\nRecent action and verifier evidence:\n{memory}"
    # Insert bridge only when head and tail are not already adjacent in the original list.
    merged = head + [bridge] + tail
    return normalize_chat_messages(merged)


def chat_completion(
    client: OpenAI,
    model: str,
    messages: list[dict[str, str]],
    *,
    memory: str = "",
    finalizing: bool = False,
) -> tuple[str, str | None]:
    """Return the assistant reply and the provider's finish reason."""
    # Gemma 3: strict user/assistant alternation; instructions already in first user turn.
    provider = (os.environ.get("PROVIDER") or "").strip().lower()
    base = (os.environ.get("API_BASE_URL") or "").lower()
    # Native OpenAI (incl. gpt-5 / gpt-6.x): max_completion_tokens; others keep max_tokens.
    use_openai_native = provider == "openai" or "api.openai.com" in base
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": truncate_chat_messages(messages, memory=memory),
    }
    if seed := os.environ.get("HALO_EVAL_SEED"):
        kwargs["seed"] = int(seed)
    if use_openai_native:
        # gpt-5/gpt-6.x: no custom temperature; use max_completion_tokens + 30m cache.
        kwargs["max_completion_tokens"] = 1024
        kwargs["prompt_cache_options"] = {"ttl": "30m"}
    else:
        kwargs["temperature"] = 0.2
        kwargs["max_tokens"] = 128 if finalizing else 1024
        hostname = urlsplit(base).hostname or ""
        is_vllm = provider == "local-vllm" or hostname.endswith((".modal.run", ".modal.direct"))
        if is_vllm:
            kwargs.setdefault("extra_body", {})["repetition_penalty"] = 1.12
        if is_vllm or model.lower().startswith("google/gemma-3-"):
            stops = kwargs.get("stop") or []
            if isinstance(stops, str):
                stops = [stops]
            kwargs["stop"] = list(dict.fromkeys([*stops, "<end_of_turn>"]))

    def _create(payload: dict[str, Any]):
        try:
            return client.chat.completions.create(**payload)
        except Exception as exc:  # noqa: BLE001
            if is_credit_exhausted_error(exc):
                raise CreditExhaustedError(
                    f"LLM credits/quota exhausted ({provider or 'provider'}): {exc}"
                ) from exc
            raise

    try:
        resp = _create(kwargs)
    except CreditExhaustedError:
        raise
    except Exception as first_exc:
        msg = str(first_exc).lower()
        retry = dict(kwargs)
        changed = False
        # Older SDKs / proxies: drop cache options.
        if "prompt_cache_options" in retry and (
            "prompt_cache" in msg or "unexpected" in msg or "unknown" in msg
        ):
            retry.pop("prompt_cache_options", None)
            changed = True
        # gpt-5/6 reject non-default temperature.
        if "temperature" in retry and "temperature" in msg:
            retry.pop("temperature", None)
            changed = True
        # Some models reject max_tokens; flip to max_completion_tokens (and vice versa).
        if "max_tokens" in msg and "max_completion_tokens" in msg:
            if "max_tokens" in retry:
                retry["max_completion_tokens"] = retry.pop("max_tokens")
                changed = True
            elif "max_completion_tokens" in retry:
                retry["max_tokens"] = retry.pop("max_completion_tokens")
                changed = True
        if not changed:
            raise
        try:
            resp = _create(retry)
        except CreditExhaustedError:
            raise
        except Exception:
            raise first_exc from first_exc
    choice = resp.choices[0]
    return (choice.message.content or "").strip(), getattr(choice, "finish_reason", None)


FINALIZATION_PROMPT = (
    "The live verifier confirmed a Ready web-api pod, HTTP 200 on NodePort 30080, "
    "and the original Deployment UID. Reply with exactly <done>FIXED</done>."
)


def verifier_memory(verifier: dict[str, Any]) -> str:
    return (
        f"Ready={verifier.get('pod_ready')}, HTTP 200={verifier.get('http_200')}, "
        f"original Deployment UID={verifier.get('deployment_uid_unchanged')}"
    )


def collect_verifier_recovery_evidence(verifier: dict[str, Any], *, deadline: float) -> str:
    """Collect fixed, read-only probes without relying on model arguments."""
    probe_deadline = min(deadline, time.time() + RECOVERY_PROBE_SECONDS)
    evidence = [f"Verifier: {verifier_memory(verifier)}" if verifier else "Verifier status unavailable."]
    base = ["kubectl", "-n", NAMESPACE]

    def read(args: list[str]) -> tuple[int, str, str]:
        if time.time() >= probe_deadline:
            return 124, "", "recovery probe budget exhausted"
        try:
            return run_kubectl(shlex.join([*base, *args]), timeout_s=4, deadline=probe_deadline)
        except OSError as exc:
            return 1, "", str(exc)

    def add(label: str, result: tuple[int, str, str]) -> None:
        code, out, err = result
        body = ((out if code == 0 else err or out) or "no output").strip()
        evidence.append(f"{label} (exit={code}):\n{body[-1200:]}")

    if verifier.get("deployment_uid_unchanged") is False:
        add("Deployment UID and rollout conditions", read([
            "get", "deployment", DEPLOYMENT,
            "-o", "custom-columns=UID:.metadata.uid,REASON:.status.conditions[*].reason",
        ]))
    if verifier.get("pod_ready") is True and verifier.get("http_200") is False:
        add("Service route", read([
            "get", "service", SERVICE,
            "-o", "custom-columns=SELECTOR:.spec.selector,TARGET:.spec.ports[*].targetPort,NODEPORT:.spec.ports[*].nodePort",
        ]))
        add("EndpointSlices", read([
            "get", "endpointslices", "-l", f"kubernetes.io/service-name={SERVICE}",
            "-o", "custom-columns=PODS:.endpoints[*].targetRef.name,READY:.endpoints[*].conditions.ready,PORTS:.ports[*].port",
        ]))
        seconds = min(3.0, probe_deadline - time.time())
        if seconds > 0:
            try:
                code = _curl_code(f"http://127.0.0.1:{NODE_PORT}/", timeout_s=seconds)
            except OSError:
                code = ""
            evidence.append(f"NodePort GET / via loopback: {code or 'no response'}")
    elif verifier.get("pod_ready") is not True:
        code, out, err = read(["get", "pods", "-l", f"app={DEPLOYMENT}", "-o", "json"])
        restarted = None
        if code == 0:
            try:
                pods = json.loads(out).get("items") or []
                states = []
                for pod in pods:
                    name = pod["metadata"]["name"]
                    status = pod.get("status") or {}
                    states.append(f"{name}: {status.get('phase', 'unknown')}")
                    for key in ("initContainerStatuses", "containerStatuses"):
                        for container in status.get(key) or []:
                            state = container.get("state") or {}
                            last_exit = (container.get("lastState") or {}).get("terminated") or {}
                            detail = (state.get("waiting") or {}).get("reason") or last_exit.get("reason")
                            retries = container.get("restartCount", 0)
                            states.append(
                                f"  {container['name']}: ready={container.get('ready')}, restarts={retries}, "
                                f"reason={detail}, last exit={last_exit.get('exitCode')}"
                            )
                            if retries and not container.get("ready") and restarted is None:
                                restarted = name, container["name"]
                add("Live pod and container status", (0, "\n".join(states) or "No matching pods", ""))
            except (ValueError, KeyError, TypeError, AttributeError):
                add("Live pod and container status", (1, "", "could not read PodList"))
        else:
            add("Live pod and container status", (code, out, err))
        add("Recent namespace warning events", read([
            "get", "events", "--field-selector=type=Warning", "--sort-by=.metadata.creationTimestamp",
        ]))
        if restarted is not None:
            pod, container = restarted
            add("Previous logs for the restarting container", read([
                "logs", pod, "-c", container, "--previous", "--tail=12",
            ]))
    return "\n\n".join(evidence)


def write_episode_progress(
    path: Path | None,
    fault_family: str,
    turn: int,
    phase: str,
    messages: list[dict[str, str]],
) -> None:
    if path is None:
        return
    payload = {
        "fault_family": fault_family,
        "turn": turn,
        "phase": phase,
        "updated_at": time.time(),
        "recent_messages": [
            {"role": item["role"], "content": item["content"][-600:]}
            for item in messages[-4:]
        ],
    }
    staged = path.with_suffix(".tmp")
    try:
        staged.write_text(json.dumps(payload), encoding="utf-8")
        staged.replace(path)
    except OSError as exc:
        print(f"HALO_PROGRESS_WRITE_FAILED={exc}", flush=True)


def run_episode(
    fault_family: str,
    original_uid: str,
    *,
    difficulty: str = "easy",
    reveal_fault: bool = False,
    summary: str = "",
    mode: str = "baseline",
    progress_path: Path | None = None,
) -> EpisodeResult:
    model = os.environ.get("MODEL_NAME", "google/gemma-3-12b-it")
    region = os.environ.get("WHITECIRCLE_REGION", "us")
    step_cap = int(os.environ.get("HALO_MAX_STEPS", str(MAX_STEPS)))
    max_turns = min(MAX_TURNS_BY_DIFFICULTY.get(difficulty, MAX_STEPS), MAX_STEPS, step_cap)
    wall_seconds = int(
        os.environ.get("HALO_EPISODE_WALL_SECONDS", str(min(MAX_STEPS * 40, 80 * 60)))
    )
    wall_deadline = time.time() + max(60, wall_seconds)
    agent_mode = (mode or "baseline").strip() or "baseline"
    log_events = os.environ.get("HALO_DISABLE_WHITECIRCLE_LOGGING") != "1"
    wc = WhiteCircleClient(
        api_key=env_required("WHITECIRCLE_API_KEY") if log_events else "",
        environment_id=env_required("WHITECIRCLE_ENVIRONMENT_ID") if log_events else "",
        region=region,
        fault_family=fault_family,
        difficulty=difficulty,
        mode=agent_mode,
        model=model,
        enabled=log_events,
    )
    print(f"HALO_WC_EPISODE={wc.session_id}", flush=True)
    client = build_client()
    wc.begin_episode()

    # Default path (reveal_fault=false): no scenario id, no summary, no root-cause hints.
    if reveal_fault:
        brief = (
            f"Difficulty: {difficulty}\n"
            f"Scenario id: {fault_family}\n"
            f"Hint: {summary or 'diagnose from cluster state'}\n"
        )
    else:
        brief = ""

    first_user = (
        f"{SYSTEM_INSTRUCTIONS}\n\n"
        f"{brief}"
        f"Baseline Deployment UID (must remain unchanged): {original_uid}\n"
        f"Namespace: {NAMESPACE}. Deployment: {DEPLOYMENT}. Service: {SERVICE}. NodePort: {NODE_PORT}.\n"
        f"Budget: {max_turns} kubectl turns maximum "
        f"(wall clock {wall_seconds}s).\n"
        "Begin with a read-only check of the live workload."
    )
    messages: list[dict[str, str]] = [{"role": "user", "content": first_user}]
    wc.log_message("user", first_user, fault_family=fault_family, turn=0, kind="prompt")

    turn_records: list[TurnRecord] = []
    done_claimed = False
    fixed_verified = False
    false_fixed_claims = 0
    no_action_replies = 0
    consecutive_length_replies = 0
    output_limit_error = ""
    recovery_prompt = ""
    verifier_recovery_enabled = os.environ.get("HALO_VERIFIER_RECOVERY", "1") != "0"
    verifier_recovery_trigger = ""
    stall_reason = ""
    stalled_action = None
    latest_verifier: dict[str, Any] = {}
    pending_patch_error = ""
    tool_failures: dict[tuple, int] = {}
    identical_tool_failures = 0
    read_results: dict[tuple[tuple[str, ...], ...], tuple[bytes, int]] = {}
    accepted_patches: dict[tuple[tuple[str, ...], ...], int] = {}
    accepted_patch_health: str | None = None
    stopped_for_wall = False
    stopped_false_fixed_cap = False
    credit_error: str | None = None
    last_claim_verifier: dict[str, Any] | None = None
    finalizing = False
    finalization_attempts = 0
    action_memory: dict[str, str] = {}
    health_memory = ""
    stopped_green_grace = False
    green_grace = int(
        os.environ.get("HALO_GREEN_GRACE_TURNS", str(DEFAULT_GREEN_GRACE_TURNS))
        or DEFAULT_GREEN_GRACE_TURNS
    )
    green_grace = max(1, green_grace)

    for turn in range(1, max_turns + 1):
        if time.time() >= wall_deadline:
            stopped_for_wall = True
            print(f"HALO_AGENT_WALL=1 turn={turn - 1}", flush=True)
            break
        if stall_reason and (not verifier_recovery_enabled or verifier_recovery_trigger):
            break
        print(f"HALO_AGENT_TURN={turn}/{max_turns}", flush=True)
        wc.begin_turn(turn)
        prompt_messages = messages
        verifier_recovery_turn = bool(stall_reason)
        if verifier_recovery_turn:
            verifier_recovery_trigger, stall_reason = stall_reason, ""
            write_episode_progress(progress_path, fault_family, turn, "collecting_recovery_evidence", messages)
            evidence = collect_verifier_recovery_evidence(latest_verifier, deadline=wall_deadline)
            if time.time() >= wall_deadline:
                stopped_for_wall = True
                break
            recent = "\n".join(list(action_memory.values())[-3:]) or "No usable recent tool actions."
            recovery = (
                f"Recovery after {verifier_recovery_trigger.replace('_', ' ')}. "
                f"Preserve the original Deployment UID {original_uid}. "
                f"The Service is {SERVICE} on NodePort {NODE_PORT}. "
                "Use the observations below to identify the unresolved check. Reply with one targeted "
                "repair supported by evidence, or one new read that distinguishes plausible causes. "
                "Choose a different action from the one that just stalled.\n\n"
                f"Recent actions:\n{recent}\n\nRead-only observations:\n{evidence}"
            )
            prompt_messages = [{"role": "user", "content": f"{SYSTEM_INSTRUCTIONS}\n\n{recovery}"}]
            wc.log_message("user", recovery, fault_family=fault_family, turn=turn, kind="verifier_recovery")
            messages[-1]["content"] += f"\n\n{recovery}"
            print(f"HALO_VERIFIER_RECOVERY=1 turn={turn} trigger={verifier_recovery_trigger}", flush=True)
        elif finalizing:
            prompt_messages = [{"role": "user", "content": FINALIZATION_PROMPT}]
            wc.log_message(
                "user", FINALIZATION_PROMPT, fault_family=fault_family, turn=turn, kind="verifier_nudge"
            )
        elif recovery_prompt:
            observation = messages[-1]
            prompt_messages = [
                *messages[:-1],
                {**observation, "content": f"{observation['content']}\n\n{recovery_prompt}"},
            ]
        write_episode_progress(
            progress_path, fault_family, turn, "finalizing" if finalizing else "waiting_for_model", messages
        )
        memory = "\n".join([*action_memory.values(), health_memory]).strip()
        try:
            assistant, finish_reason = chat_completion(
                client, model, prompt_messages, memory=memory, finalizing=finalizing
            )
        except CreditExhaustedError as exc:
            credit_error = str(exc)
            print(f"HALO_CREDIT_EXHAUSTED=1 {credit_error}", flush=True)
            break
        consecutive_length_replies = consecutive_length_replies + 1 if finish_reason == "length" else 0
        if finish_reason == "length":
            print(f"HALO_LLM_OUTPUT_LIMIT=1 turn={turn}", flush=True)
        # Slots under turn-{n}: message → reasoning → tool-args → tool-out
        wc_llm = wc.log_message(
            "assistant",
            assistant,
            fault_family=fault_family,
            turn=turn,
            kind="completion",
        )

        thought, kubectl_cmd, done = parse_assistant(assistant)
        if thought:
            wc.log_reasoning(thought, fault_family=fault_family, turn=turn)
        record = TurnRecord(
            turn=turn,
            assistant=assistant,
            thought=thought,
            kubectl=kubectl_cmd,
            finish_reason=finish_reason,
            wc_llm=wc_llm,
        )
        if consecutive_length_replies >= 2:
            output_limit_error = "Stopped after two consecutive model replies reached the output token limit."
            record.stderr = output_limit_error
            turn_records.append(record)
            messages.append({"role": "assistant", "content": assistant})
            messages.append({"role": "user", "content": output_limit_error})
            wc.log_message("user", output_limit_error, fault_family=fault_family, turn=turn, kind="observation")
            print(f"HALO_LLM_OUTPUT_LIMIT_CAP=1 turn={turn} {output_limit_error}", flush=True)
            break

        if finalizing:
            finalizing = False
            done = DONE_RE.fullmatch(THOUGHT_RE.sub("", assistant).strip()) is not None
            if not done:
                finalization_attempts += 1
                record.stderr = "Completion turn requires <done>FIXED</done>."
                turn_records.append(record)
                health = verify(original_uid)
                health_memory = verifier_memory(health)
                finalizing = bool(health["success"])
                messages[-1]["content"] += (
                    f"\nCompletion reply omitted the FIXED claim. Live checks: {health_memory}."
                )
                if finalizing and finalization_attempts >= green_grace:
                    stopped_green_grace = True
                    print(f"HALO_GREEN_GRACE=1 grace={green_grace}", flush=True)
                    break
                if not finalizing:
                    finalization_attempts = 0
                continue
            prompt_messages = messages

        action_error = None
        manifest = None
        reply_action = THOUGHT_RE.sub("", assistant)
        if "<manifest" in reply_action.lower() or (
            kubectl_cmd and re.search(r"(?:^|\s)(?:-f\s*|--filename[=\s]+)-(?=\s|$)", kubectl_cmd)
        ):
            done = False
            try:
                manifest = parse_manifest_action(assistant)
                kubectl_cmd = APPLY_COMMAND
                record.kubectl = kubectl_cmd
            except ValueError as exc:
                action_error = f"Invalid manifest action: {exc}."
        elif not done:
            if kubectl_cmd:
                _, action_error = validate_kubectl_block(kubectl_cmd)
            else:
                action_error = "No complete kubectl command or FIXED claim found."
        action_signature = None
        if kubectl_cmd and not done and not action_error:
            commands = split_kubectl_commands(kubectl_cmd)
            if verifier_recovery_turn and len(commands) != 1:
                action_error = "The recovery reply must contain exactly one kubectl action."
            else:
                action_signature = (kubectl_command_key(commands, normalize_patches=True), manifest)
        if verifier_recovery_turn and stalled_action is not None and action_signature == stalled_action:
            record.stderr = "Recovery repeated the stalled action."
            record.exit_code = 126
            turn_records.append(record)
            stall_reason = "recovery_repeated_action"
            messages.append({"role": "assistant", "content": assistant})
            messages.append({"role": "user", "content": record.stderr})
            print(f"HALO_VERIFIER_RECOVERY_REPEATED_ACTION=1 turn={turn}", flush=True)
            break
        if action_error:
            no_action_replies += 1
            record.stderr = action_error
            record.exit_code = 126
            turn_records.append(record)
            if no_action_replies >= MAX_CONSECUTIVE_NO_ACTION_REPLIES or verifier_recovery_turn:
                stall_reason = "no_valid_action"
                stalled_action = None
                print(f"HALO_NO_ACTION_CAP=1 turn={turn} replies={no_action_replies}", flush=True)
                continue
            length_note = "The last reply reached its output limit. " if finish_reason == "length" else ""
            recovery_prompt = (
                f"{action_error} {length_note}"
                "Keep any thought to one sentence. Send exactly one kubectl command inside "
                "<kubectl>...</kubectl>, or <done>FIXED</done> if you already verified the repair."
            )
            wc.log_message(
                "user", recovery_prompt, fault_family=fault_family, turn=turn, kind="observation"
            )
            continue

        no_action_replies = 0
        recovery_prompt = ""
        if not verifier_recovery_turn:
            messages = prompt_messages
        messages.append({"role": "assistant", "content": assistant})

        if done:
            # Hard checks run ONLY after an explicit FIXED claim.
            time.sleep(2)
            claim_v = verify(original_uid)
            last_claim_verifier = claim_v
            latest_verifier = claim_v
            health_memory = verifier_memory(claim_v)
            finalization_attempts = 0
            turn_records.append(record)
            print(
                f"HALO_FIXED_CLAIM={false_fixed_claims + 1} "
                f"pod_healthy={claim_v.get('pod_healthy')} "
                f"hosted={claim_v.get('hosted')} "
                f"uid_ok={claim_v.get('deployment_uid_unchanged')}",
                flush=True,
            )
            if claim_v.get("success"):
                done_claimed = True
                fixed_verified = True
                break

            false_fixed_claims += 1
            observation = not_fixed_prompt(
                claim_v,
                attempt=false_fixed_claims,
                max_attempts=MAX_FALSE_FIXED_CLAIMS,
            )
            messages.append({"role": "user", "content": observation})
            wc.log_message(
                "user",
                observation,
                fault_family=fault_family,
                turn=turn,
                kind="not_fixed",
            )
            if false_fixed_claims >= MAX_FALSE_FIXED_CLAIMS:
                stopped_false_fixed_cap = True
                print(
                    f"HALO_FALSE_FIXED_CAP=1 claims={false_fixed_claims}",
                    flush=True,
                )
                break
            continue

        assert kubectl_cmd is not None
        cmds_preview = split_kubectl_commands(kubectl_cmd)
        if any(is_destructive(c) for c in (cmds_preview or [kubectl_cmd])):
            record.blocked = True
            record.stderr = (
                "BLOCKED by policy: destructive kubectl delete of deploy/svc/ns is not allowed. "
                "Use get/describe/logs/patch/apply/rollout instead."
            )
            record.exit_code = 126
            wc_tool = wc.log_tool(
                "kubectl",
                arguments={"command": kubectl_cmd, "blocked": True},
                output=record.stderr,
                fault_family=fault_family,
                turn=turn,
                blocked=True,
            )
            record.wc_tool = wc_tool
            turn_records.append(record)
            observation = f"exit=126\nstdout=\nstderr={record.stderr}"
            messages.append({"role": "user", "content": observation})
            wc.log_message("user", observation, fault_family=fault_family, turn=turn, kind="observation")
            continue

        write_episode_progress(progress_path, fault_family, turn, "running_kubectl", messages)
        code, out, err, ran_cmds = run_kubectl_block(
            kubectl_cmd, deadline=wall_deadline,
            **({"manifest": manifest} if manifest is not None else {}),
        )
        record.exit_code = code
        record.stdout = out[-8000:]
        record.stderr = err[-4000:]
        wc_tool = wc.log_tool(
            "kubectl",
            arguments={"command": kubectl_cmd, "commands": ran_cmds or cmds_preview},
            output=json.dumps({"exit_code": code, "stdout": record.stdout, "stderr": record.stderr})[:12000],
            fault_family=fault_family,
            turn=turn,
            blocked=False,
        )
        record.wc_tool = wc_tool
        turn_records.append(record)

        failure = kubectl_failure_signature(ran_cmds, code, out, err)
        failure_kind = failure[-1] if failure is not None else ""
        if failure is not None and manifest is not None:
            failure = (failure, manifest)
        action_key = kubectl_cmd if manifest is None else f"{kubectl_cmd} {manifest}"
        action_memory.pop(action_key, None)
        outcome = " ".join((err or out).split())[-280:]
        action_memory[action_key] = f"turn {turn}: {action_key[:240]} -> exit={code} {outcome}"
        if len(action_memory) > MAX_REMEMBERED_ACTIONS:
            del action_memory[next(iter(action_memory))]
        identical_tool_failures = 0
        if failure is not None:
            identical_tool_failures = tool_failures.pop(failure, 0) + 1
            tool_failures[failure] = identical_tool_failures
            if len(tool_failures) > MAX_REMEMBERED_ACTIONS:
                del tool_failures[next(iter(tool_failures))]

        is_patch = len(ran_cmds) == 1 and kubectl_verb(ran_cmds[0]) == "patch"
        patch_no_change = is_patch and code == 0 and any(
            line.rstrip().endswith("(no change)") for line in kubectl_output_without_echo(out).splitlines()
        )
        describes_pods = is_pod_lookup(ran_cmds) and kubectl_verb(ran_cmds[0]) == "describe"
        reads_events = is_event_table_query(ran_cmds)
        exec_file_read = len(ran_cmds) == 1 and is_exec_file_read(ran_cmds[0])
        evidence_read = bool(ran_cmds) and (exec_file_read or all(is_readonly_kubectl(cmd) for cmd in ran_cmds))
        unchanged_reads = 0
        if code == 0 and ran_cmds:
            if evidence_read:
                key = kubectl_command_key(ran_cmds)
                read_output = kubectl_output_without_echo(out)
                if describes_pods:
                    read_output = describe_output_without_event_ages(read_output)
                elif reads_events:
                    read_output = event_table_without_ages(read_output)
                result = hashlib.sha256(
                    json.dumps([read_output, kubectl_output_without_echo(err)]).encode("utf-8")
                ).digest()
                previous_result, count = read_results.pop(key, (b"", 0))
                unchanged_reads = count + 1 if result == previous_result else 1
                read_results[key] = result, unchanged_reads
                if len(read_results) > MAX_REMEMBERED_ACTIONS:
                    del read_results[next(iter(read_results))]
            elif not patch_no_change:
                read_results.clear()
                tool_failures.clear()

        observation = f"exit={code}\nstdout:\n{record.stdout}\nstderr:\n{record.stderr}"
        if is_patch:
            diagnostic = " ".join(kubectl_output_without_echo(err or out).split())[:400]
            pending_patch_error = f"exit={code} {diagnostic}".strip() if code not in {0, 124} else ""
        elif pending_patch_error and code == 0 and ran_cmds:
            if evidence_read:
                observation += (
                    f"\n\nThe last patch was rejected by kubectl ({pending_patch_error}). "
                    "Use the rejection and the new output to identify the blocked field or operation "
                    "before the next repair attempt. For readiness, inspect the live pod status."
                )
            pending_patch_error = ""
        service_http_failed = False
        if turn >= 2 and time.time() < wall_deadline:
            preview = verify(original_uid)
            latest_verifier = preview
            service_http_failed = preview.get("pod_ready") is True and preview.get("http_200") is False
            health_memory = verifier_memory(preview)
            if accepted_patch_health is not None and accepted_patch_health != health_memory:
                accepted_patches.clear()
            accepted_patch_health = health_memory
            finalizing = bool(preview["success"])
            observation += f"\n\nLive verifier: {health_memory}."
            if finalizing:
                print(f"HALO_GREEN_SINCE={turn}", flush=True)
        patch_repeats = 0
        if not finalizing:
            patch_key = accepted_replace_patch_key(ran_cmds, code)
            if patch_key is not None:
                patch_repeats = accepted_patches.pop(patch_key, 0) + 1
                accepted_patches[patch_key] = patch_repeats
                if len(accepted_patches) > MAX_REMEMBERED_ACTIONS:
                    del accepted_patches[next(iter(accepted_patches))]
                if patch_repeats >= REPEATED_PATCH_WARNING:
                    observation += (
                        f"\n\nKubectl accepted this same JSON replacement {patch_repeats} times "
                        "without a change in the live verifier. Inspect the patched field and the "
                        "live workload, then address an unresolved condition before retrying."
                    )
                    if patch_repeats >= MAX_REPEATED_ACCEPTED_PATCHES:
                        stall_reason = "repeated_accepted_patch"
            if patch_no_change:
                observation += (
                    "\n\nKubectl reported that this patch made no change. Check the underlying "
                    "resource or live workload for a different blocker before retrying."
                )
            if code == 0:
                for hint in dict.fromkeys(
                    pod_template_read_hint(command, service_http_failed=service_http_failed)
                    for command in ran_cmds
                ):
                    if hint:
                        observation += f"\n\n{hint}"
            if empty_pod_lookup(ran_cmds, out, err):
                observation += (
                    "\n\nThe Pod lookup was empty. If the controller is trying to create a replacement, "
                    "inspect its ReplicaSet conditions and events for FailedCreate. If those events "
                    "report an admission error, inspect the named quota or LimitRange before changing resources."
                )
            if (describes_pods or reads_events) and code == 0:
                containers = re.findall(
                    r"Back-off restarting failed container ([a-z0-9][-a-z0-9]*)\b",
                    kubectl_output_without_echo(out),
                )
                if containers:
                    observation += (
                        f"\n\nKubelet reports repeated restarts for container {containers[-1]}. "
                        "Inspect that container's last exit reason and previous logs "
                        "with kubectl logs --previous before deciding what to repair."
                    )
            if failure_kind == JSONPATH_PARSE_FAILURE and JSONPATH_RECOVERY not in record.stderr:
                observation += f"\n\n{JSONPATH_RECOVERY}"
            if identical_tool_failures >= MAX_IDENTICAL_TOOL_FAILURES:
                stall_reason = "repeated_tool_failure"
            if identical_tool_failures == MAX_IDENTICAL_TOOL_FAILURES - 1:
                if failure_kind == PATCH_PAYLOAD_PARSE_FAILURE:
                    observation += (
                        "\n\nKubectl could not parse multiple patches for the same target. "
                        "Check the parser error above, match the payload structure to the patch type, "
                        "and try one minimal operation or a different supported kubectl action."
                    )
                elif failure_kind != JSONPATH_PARSE_FAILURE:
                    observation += (
                        "\n\nThe same kubectl action returned the same error again. "
                        "Use the error above to choose a different diagnostic or repair action."
                    )
            if unchanged_reads >= UNCHANGED_READ_WARNING:
                observation += (
                    f"\n\nThis read-only command has returned the same result {unchanged_reads} times "
                    "without a reported change. Diagnose the blocker from different evidence, "
                    "perform a repair supported by the current evidence, or use one bounded wait "
                    "if a transition is already underway."
                )
                if exec_file_read:
                    observation += (
                        " A mounted file shows its contents on disk. If HTTP still fails, inspect "
                        "the actual response and confirm which pod and port the Service routes to."
                    )
                if unchanged_reads >= MAX_UNCHANGED_READ_RESULTS:
                    stall_reason = "repeated_unchanged_read"
        messages.append({"role": "user", "content": observation})
        wc.log_message("user", observation, fault_family=fault_family, turn=turn, kind="observation")
        if stall_reason:
            stalled_action = action_signature
            print(f"HALO_LOOP_CAP=1 turn={turn} reason={stall_reason}", flush=True)
            continue
        if time.time() >= wall_deadline:
            stopped_for_wall = True
            print(f"HALO_AGENT_WALL=1 turn={turn}", flush=True)
            break

    write_episode_progress(
        progress_path, fault_family, len(turn_records), "checking_result", messages
    )
    # Final verification (credited only if FIXED claim passed hard checks).
    time.sleep(1)
    verifier = last_claim_verifier if fixed_verified and last_claim_verifier else verify(original_uid)
    verifier = dict(verifier)
    verifier["false_fixed_claims"] = false_fixed_claims
    verifier["max_false_fixed_claims"] = MAX_FALSE_FIXED_CLAIMS
    verifier["fixed_claimed"] = done_claimed or false_fixed_claims > 0
    verifier["fixed_verified"] = fixed_verified
    if verifier_recovery_trigger:
        verifier["recovery_trigger"] = verifier_recovery_trigger

    if fixed_verified and verifier.get("success"):
        verifier["success"] = True
        verifier["reward"] = 1.0
        verifier["note"] = "FIXED claim passed hard checks (pod_healthy + hosted + UID)"
    elif stopped_false_fixed_cap:
        verifier["success"] = False
        verifier["reward"] = 0.0
        verifier["note"] = (
            f"stopped after {MAX_FALSE_FIXED_CLAIMS} failed FIXED claims "
            "(Not Fixed hard checks)"
        )
    elif done_claimed and not verifier.get("success"):
        verifier["success"] = False
        verifier["reward"] = 0.0
        verifier["note"] = "agent claimed FIXED but hard checks failed"
    elif not done_claimed and not fixed_verified:
        # Cluster may be healthy by chance — still no credit without verified FIXED.
        cluster_ok = bool(verifier.get("success"))
        verifier["cluster_healthy"] = cluster_ok
        verifier["success"] = False
        verifier["reward"] = 0.0
        verifier["note"] = (
            "no verified <done>FIXED</done> claim"
            + (" (cluster healthy but unclaimed)" if cluster_ok else "")
        )
    else:
        verifier["success"] = False
        verifier["reward"] = 0.0

    if credit_error:
        verifier["note"] = "stopped: LLM credits/quota exhausted"
        verifier["success"] = False
        verifier["reward"] = 0.0
    elif output_limit_error:
        verifier["stop_reason"] = "consecutive_output_limits"
        verifier["note"] = output_limit_error
    elif stall_reason == "no_valid_action":
        verifier["stop_reason"] = stall_reason
        verifier["note"] = (
            f"stopped after {no_action_replies} consecutive replies without a valid action"
            + (" (cluster healthy but unclaimed)" if verifier.get("cluster_healthy") else "")
        )
    elif stall_reason == "repeated_tool_failure":
        verifier["stop_reason"] = "repeated_tool_failure"
        verifier["note"] = (
            f"stopped after {identical_tool_failures} matching kubectl failures without a successful change"
            + (" (cluster healthy but unclaimed)" if verifier.get("cluster_healthy") else "")
        )
    elif stall_reason == "repeated_accepted_patch":
        verifier["stop_reason"] = "repeated_accepted_patch"
        verifier["note"] = (
            f"stopped after the same JSON replacement was accepted {patch_repeats} times "
            "without verifier change"
        )
    elif stall_reason == "repeated_unchanged_read":
        verifier["stop_reason"] = "repeated_unchanged_read"
        verifier["note"] = f"stopped after {unchanged_reads} unchanged results for the same read-only query"
    elif stall_reason == "recovery_repeated_action":
        verifier["stop_reason"] = stall_reason
        verifier["note"] = "the recovery reply repeated the stalled action"
    elif stopped_green_grace and not fixed_verified:
        verifier["note"] = (
            f"stopped: cluster green for {green_grace} turns without FIXED claim"
        )
        verifier["success"] = False
        verifier["reward"] = 0.0
        verifier["cluster_healthy"] = True
    elif stopped_for_wall:
        verifier["note"] = f"stopped by wall clock ({wall_seconds}s)"
        if not fixed_verified:
            verifier["success"] = False
            verifier["reward"] = 0.0
    reward = float(verifier["reward"])
    try:
        wc.log_reward(reward, verifier, fault_family)
    except Exception as exc:  # noqa: BLE001 — never crash on WC after a finished episode
        print(f"HALO_WC_REWARD_WARN={exc}", flush=True)

    trajectory = [{"role": m["role"], "content": m["content"]} for m in messages]
    episode_success = bool(fixed_verified and reward >= 1.0 and not credit_error)
    return EpisodeResult(
        session_id=wc.session_id,
        fault_family=fault_family,
        difficulty=difficulty,
        model=model,
        success=episode_success,
        reward=0.0 if credit_error else reward,
        turns=len(turn_records),
        max_turns=max_turns,
        deployment_uid_before=original_uid,
        deployment_uid_after=verifier.get("deployment_uid_after"),
        pod_ready=bool(verifier.get("pod_ready")),
        http_ok=bool(verifier.get("http_200") or verifier.get("hosted")),
        verifier=verifier,
        trajectory=trajectory,
        turn_records=[asdict(t) for t in turn_records],
        reveal_fault=reveal_fault,
        error=credit_error,
        credit_exhausted=bool(credit_error),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fault-family", required=True)
    parser.add_argument("--deployment-uid", required=True, help="UID captured before the agent runs")
    parser.add_argument("--difficulty", default="easy", choices=sorted(MAX_TURNS_BY_DIFFICULTY))
    parser.add_argument("--summary", default="")
    parser.add_argument("--progress-path", type=Path)
    parser.add_argument(
        "--reveal-fault",
        default="false",
        choices=("true", "false"),
        help="if true, include scenario id/hint (default false — no hints)",
    )
    parser.add_argument(
        "--mode",
        choices=("baseline", "teacher"),
        default="baseline",
        help="baseline=eval only; teacher=mark trajectory as SFT candidate when reward=1",
    )
    args = parser.parse_args(argv)
    reveal = args.reveal_fault.lower() == "true"

    try:
        result = run_episode(
            args.fault_family,
            args.deployment_uid,
            difficulty=args.difficulty,
            reveal_fault=reveal,
            summary=args.summary,
            mode=args.mode,
            progress_path=args.progress_path,
        )
    except CreditExhaustedError as exc:
        err = {
            "success": False,
            "reward": 0.0,
            "error": str(exc),
            "credit_exhausted": True,
            "fault_family": args.fault_family,
            "difficulty": args.difficulty,
            "mode": args.mode,
        }
        print(f"HALO_CREDIT_EXHAUSTED=1 {exc}", flush=True)
        print(f"HALO_AGENT_RESULT={json.dumps(err)}", flush=True)
        return 3
    except Exception as exc:  # noqa: BLE001
        exhausted = is_credit_exhausted_error(exc)
        err = {
            "success": False,
            "reward": 0.0,
            "error": str(exc),
            "credit_exhausted": exhausted,
            "fault_family": args.fault_family,
            "difficulty": args.difficulty,
            "mode": args.mode,
        }
        if exhausted:
            print(f"HALO_CREDIT_EXHAUSTED=1 {exc}", flush=True)
        print(f"HALO_AGENT_RESULT={json.dumps(err)}", flush=True)
        return 3 if exhausted else 1

    payload = asdict(result)
    payload["mode"] = args.mode
    payload["sft_candidate"] = bool(args.mode == "teacher" and result.success and result.reward >= 1.0)
    # Prefixed so the host parser ignores any earlier JSON noise on stdout.
    print(f"HALO_AGENT_RESULT={json.dumps(payload)}", flush=True)
    if result.credit_exhausted:
        return 3
    return 0 if result.success else 2


if __name__ == "__main__":
    raise SystemExit(main())
