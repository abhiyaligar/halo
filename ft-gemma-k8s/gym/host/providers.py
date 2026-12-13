"""LLM provider config from .env + CLI flags (openai / mistral / openrouter).

Preferred flow (non-interactive):
  put keys in the repo-root .env (halo-private/.env), then:
    python setup_and_run.py --mode 3 --yes --openai --fault-from 1 --fault-to 60
    python setup_and_run.py --mode 3 --yes --route openai:1-60 --route mistral:61-100 --detach

.env keys (see .env.example):
  OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL
  MISTRAL_API_KEY / MISTRAL_BASE_URL / MISTRAL_MODEL
  OPENROUTER_API_KEY / API_BASE_URL / MODEL_NAME   (legacy default)
"""

from __future__ import annotations

import argparse
import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from typing import Any

from dotenv import dotenv_values

PROVIDER_DEFAULTS: dict[str, dict[str, str]] = {
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "google/gemma-3-12b-it",
        "key_env": "OPENROUTER_API_KEY",
        "base_env": "API_BASE_URL",
        "model_env": "MODEL_NAME",
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4.1",
        "key_env": "OPENAI_API_KEY",
        "base_env": "OPENAI_BASE_URL",
        "model_env": "OPENAI_MODEL",
    },
    "mistral": {
        "base_url": "https://api.mistral.ai/v1",
        # Hosted DeepSeek on Mistral (TPM 10M / ~22.22 RPS).
        "model": "deepseek-v4-1-flash-1017",
        "key_env": "MISTRAL_API_KEY",
        "base_env": "MISTRAL_BASE_URL",
        "model_env": "MISTRAL_MODEL",
    },
}

# Documented DeepSeek-on-Mistral limits (keep parallel sandboxes under RPS).
MISTRAL_DEEPSEEK_RPS = 22.22
MISTRAL_DEEPSEEK_TPM = 10_000_000
MISTRAL_RECOMMENDED_MAX_PARALLEL = 15


ROUTE_RE = re.compile(
    r"^(?P<provider>openai|mistral|openrouter):(?P<start>\d+)\s*-\s*(?P<end>\d+)$",
    re.I,
)


@dataclass
class ProviderConfig:
    name: str
    model: str
    base_url: str
    api_key: str

    def as_model_values(self) -> dict[str, str]:
        """Values merged into host env dict for sandbox_env()."""
        return {
            "MODEL_NAME": self.model,
            "API_BASE_URL": self.base_url.rstrip("/"),
            "MODEL_API_KEY": self.api_key,
            # Keep legacy key name populated so older paths still work.
            "OPENROUTER_API_KEY": self.api_key,
            "PROVIDER": self.name,
        }


def read_dotenv(env_path: Path) -> dict[str, str]:
    if not env_path.is_file():
        return {}
    return {k: v for k, v in dotenv_values(env_path).items() if v}


def resolve_provider(
    name: str,
    *,
    dotenv: dict[str, str],
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
) -> ProviderConfig:
    name = name.lower().strip()
    if name not in PROVIDER_DEFAULTS:
        raise SystemExit(f"unknown provider {name!r}; choose openai|mistral|openrouter")
    meta = PROVIDER_DEFAULTS[name]
    base = (
        (base_url or "").strip()
        or dotenv.get(meta["base_env"], "").strip()
        or meta["base_url"]
    )
    target = urlsplit(base)
    modal_endpoint = (
        name == "openrouter"
        and target.scheme == "https"
        and (target.hostname or "").endswith((".modal.direct", ".modal.run"))
    )
    key_name = "MODEL_API_KEY" if modal_endpoint else meta["key_env"]
    key = (api_key or "").strip() or dotenv.get(key_name, "").strip()
    # Fallbacks for openrouter legacy names already covered; for openai/mistral
    # also allow generic MODEL_NAME/API_BASE_URL if specific unset and flag selected.
    if name != "openrouter":
        if not dotenv.get(meta["base_env"]) and not base_url:
            # keep provider default unless user set generic intentionally with flag overrides
            base = (base_url or "").strip() or meta["base_url"]
    model_name = (
        (model or "").strip()
        or dotenv.get(meta["model_env"], "").strip()
        or meta["model"]
    )
    if not key:
        raise SystemExit(
            f"provider {name}: missing API key — set {key_name} in .env "
            f"or pass --api-key"
        )
    return ProviderConfig(name=name, model=model_name, base_url=base.rstrip("/"), api_key=key)


def active_provider_from_args(args: argparse.Namespace) -> str:
    if getattr(args, "openai", False):
        return "openai"
    if getattr(args, "mistral", False):
        return "mistral"
    if getattr(args, "openrouter", False):
        return "openrouter"
    # Default: openrouter (current competition default)
    return "openrouter"


def parse_route(spec: str) -> tuple[str, int, int]:
    m = ROUTE_RE.match(spec.strip())
    if not m:
        raise SystemExit(
            f"invalid --route {spec!r}; expected provider:start-end "
            f"(e.g. openai:1-60 or mistral:61-100)"
        )
    start, end = int(m.group("start")), int(m.group("end"))
    if start < 1 or end < start:
        raise SystemExit(f"invalid range in --route {spec!r}")
    return m.group("provider").lower(), start, end


def slice_faults_1based(faults: list[str], start: int, end: int) -> list[str]:
    """Inclusive 1-based indices into the ordered fault list."""
    if start < 1:
        raise SystemExit("--fault-from must be >= 1")
    if end > len(faults):
        raise SystemExit(
            f"--fault-to/{end} exceeds catalog size {len(faults)}"
        )
    if end < start:
        raise SystemExit("fault range end must be >= start")
    return faults[start - 1 : end]


def apply_provider_to_values(values: dict[str, str], provider: ProviderConfig) -> dict[str, str]:
    out = dict(values)
    out.update(provider.as_model_values())
    return out


def build_provider_jobs(
    args: argparse.Namespace,
    *,
    dotenv: dict[str, str],
    faults: list[str],
) -> list[dict[str, Any]]:
    """Return list of {provider, faults, provider_config} jobs.

    Priority:
      1) repeated --route openai:1-60 --route mistral:61-100
      2) --fault-from/--fault-to with --openai|--mistral|--openrouter
      3) single provider over full fault list
    """
    routes = list(getattr(args, "route", None) or [])
    jobs: list[dict[str, Any]] = []
    cli_model = (getattr(args, "model", None) or "").strip() or None
    cli_base = (getattr(args, "base_url", None) or "").strip() or None
    cli_key = (getattr(args, "api_key", None) or "").strip() or None

    if routes:
        # Multi-route: each provider reads its own .env keys.
        # Shared --api-key/--model/--base-url only apply when there is a single route.
        shared_ok = len(routes) == 1
        seen: set[str] = set()
        for spec in routes:
            provider_name, start, end = parse_route(spec)
            chunk = slice_faults_1based(faults, start, end)
            overlap = seen.intersection(chunk)
            if overlap:
                raise SystemExit(f"--route overlap on faults: {sorted(overlap)[:5]}")
            seen.update(chunk)
            cfg = resolve_provider(
                provider_name,
                dotenv=dotenv,
                model=cli_model if shared_ok else None,
                base_url=cli_base if shared_ok else None,
                api_key=cli_key if shared_ok else None,
            )
            jobs.append(
                {
                    "provider": provider_name,
                    "faults": chunk,
                    "from": start,
                    "to": end,
                    "config": cfg,
                }
            )
        return jobs

    provider_name = active_provider_from_args(args)
    start = int(getattr(args, "fault_from", 0) or 0)
    end = int(getattr(args, "fault_to", 0) or 0)
    if start or end:
        if not start:
            start = 1
        if not end:
            end = len(faults)
        chunk = slice_faults_1based(faults, start, end)
    else:
        chunk = list(faults)
        start, end = 1, len(faults)

    cfg = resolve_provider(
        provider_name,
        dotenv=dotenv,
        model=cli_model,
        base_url=cli_base,
        api_key=cli_key,
    )
    jobs.append(
        {
            "provider": provider_name,
            "faults": chunk,
            "from": start,
            "to": end,
            "config": cfg,
        }
    )
    return jobs


def add_provider_args(parser: argparse.ArgumentParser) -> None:
    g = parser.add_argument_group("LLM provider (.env preferred)")
    g.add_argument(
        "--yes",
        "-y",
        action="store_true",
        help="Non-interactive: read repo-root .env only (no prompts). Required keys must exist.",
    )
    g.add_argument("--openai", action="store_true", help="Use OpenAI (.env OPENAI_* or --api-key/--base-url/--model)")
    g.add_argument("--mistral", action="store_true", help="Use Mistral (.env MISTRAL_* or CLI overrides)")
    g.add_argument("--openrouter", action="store_true", help="Use OpenRouter (default if no provider flag)")
    g.add_argument("--model", default="", help="Override model id for the selected provider")
    g.add_argument("--base-url", default="", help="Override OpenAI-compatible base URL")
    g.add_argument("--api-key", default="", help="Override API key (else from .env)")
    g.add_argument(
        "--fault-from",
        type=int,
        default=0,
        help="1-based start index into the ordered catalog (inclusive)",
    )
    g.add_argument(
        "--fault-to",
        type=int,
        default=0,
        help="1-based end index into the ordered catalog (inclusive)",
    )
    g.add_argument(
        "--route",
        action="append",
        default=[],
        help=(
            "Provider+range, repeatable. Example: "
            "--route openai:1-60 --route mistral:61-100"
        ),
    )


def merge_infra(dotenv: dict[str, str], *, interactive: bool) -> tuple[dict[str, str], list[str]]:
    """Daytona + White Circle keys (shared across providers)."""
    required = (
        "DAYTONA_API_KEY",
        "WHITECIRCLE_API_KEY",
        "WHITECIRCLE_ENVIRONMENT_ID",
    )
    values: dict[str, str] = {
        "WHITECIRCLE_REGION": dotenv.get("WHITECIRCLE_REGION", "us") or "us",
    }
    missing: list[str] = []
    for key in required:
        val = (dotenv.get(key) or os.environ.get(key) or "").strip()
        if val:
            values[key] = val
        else:
            missing.append(key)
    if missing and not interactive:
        raise SystemExit(
            "missing in .env (pass keys or omit --yes to prompt): " + ", ".join(missing)
        )
    return values, missing
