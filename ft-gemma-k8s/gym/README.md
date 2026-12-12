# Halo K8s Gym

Daytona sandboxes + k3s fault episodes for baseline / teacher runs.

Config is **`.env` first**. CLI flags pick mode, catalog, LLM provider, fault ranges, and parallel sandboxes. Interactive prompts are skipped when you pass `--yes`, a provider flag, `--route`, or `--smoke`.

### Agent contract (no hints)

Suites always run with `reveal_fault=false`. The model is dropped into the broken cluster and told only to repair `prod-app` / `web-api` until Ready + `http://localhost:30080/` returns 200. It does **not** receive the fault id, summary, or root cause.

### Reward (verifier only)

Not a shaped RL curriculum. After the episode, a host verifier scores:

- **reward `1.0`** if Deployment UID unchanged, a pod is Ready, HTTP 200, and the agent claimed `<done>FIXED</done>`
- **reward `0.0`** otherwise

Teacher mode (`--mode 3`) appends trajectories with `sft_candidate` only when reward is 1.0.

---

## Quick start

```bash
# From halo-private/: put gym keys in the repo-root .env (template: ft-gemma-k8s/gym/.env.example)
# fill DAYTONA_*, WHITECIRCLE_*, OPENAI_*, MISTRAL_* (and OPENROUTER_* if needed)
cd ft-gemma-k8s/gym

# Simple interactive panel (recommended)
python tui.py
# or: python setup_and_run.py --tui

# Build snapshot (once)
python setup_and_run.py --mode 1 --yes

# Dual-provider smoke (recommended first check)
python setup_and_run.py --smoke --yes

# Credit-safe pilot: 5 hard teacher faults on OpenAI (detached)
python setup_and_run.py --pilot --yes
python setup_and_run.py --pilot --pilot-count 5 --mistral --yes

# Full split: 20 hard OpenAI + 80 (mid+hard) Mistral DeepSeek
python setup_and_run.py --full-split --yes --parallel-sandboxes 10
# Mistral model: deepseek-v4-1-flash-1017 (10M TPM · ~22.22 RPS → keep parallel ≤15)

# Observability (sandboxes / progress / SFT / budgets)
python setup_and_run.py --observe
python setup_and_run.py --observe --observe-live
python setup_and_run.py --observe --observe-watch 30

# Teacher on OpenAI, faults 1–60, detached
python setup_and_run.py --mode 3 --catalog gym --yes --openai --fault-from 1 --fault-to 60 --detach

# Split gym across providers in one command
python setup_and_run.py --mode 3 --catalog gym --yes \
  --route openai:1-60 --route mistral:61-100 --detach
```

From repo root with the project venv (Windows):

```bash
.\.venv\Scripts\python.exe ft-gemma-k8s\gym\setup_and_run.py --help
```

---

## Interactive TUI (`tui.py`)

Minimal numbered menu — no extra deps:

```bash
cd ft-gemma-k8s/gym
python tui.py
```

From `halo-private`:

```bash
.\.venv\Scripts\python.exe ft-gemma-k8s\gym\tui.py
```

Menu: status · live status · smoke · pilot 5 hard OpenAI/Mistral · fetch · fetch+delete · watch.

## Full split (`--full-split`) — 20 OpenAI hard + 80 Mistral

```bash
# Set in repo-root .env:
#   OPENAI_MODEL=gpt-6.2-sol
#   MISTRAL_MODEL=deepseek-v4-1-flash-1017

python setup_and_run.py --full-split --yes --parallel-sandboxes 10
```

Split:
- **OpenAI**: first **20** `hard_*` faults  
- **Mistral DeepSeek** (`deepseek-v4-1-flash-1017`): all **50 mid** + remaining **30 hard** = **80**

Rate limits (DeepSeek on Mistral): **10,000,000 TPM** · **~22.22 RPS**. Keep `--parallel-sandboxes` **≤ 15** on this run (TUI uses 10). Sandbox creates are staggered slightly to reduce spikes.

## Pilot (`--pilot`) — 5 hard pass

Credit-safe teacher sample before burning the full OpenAI budget:

```bash
# 5 hard faults, OpenAI, detached (default)
python setup_and_run.py --pilot --yes

# Custom count / provider
python setup_and_run.py --pilot --pilot-count 5 --openai --yes
python setup_and_run.py --pilot --pilot-count 5 --mistral --yes

# Watch progress
python setup_and_run.py --observe --observe-live
python setup_and_run.py --status   # single last_detach.json
```

Equivalent long form:

```bash
python setup_and_run.py --mode 3 --catalog gym --hard --yes --openai --detach
# then manually take first 5 — --pilot does that slice for you
```

## Observability (`--observe` / `observe.py`)

Tracks smoke results, tracked sandboxes, last status/fetch, on-disk episodes, SFT JSONL counts, and planning budgets from `observe_budgets.json` (defaults: OpenAI $100 / Mistral $100 / Daytona $300 / WC $500).

```bash
python setup_and_run.py --observe
python setup_and_run.py --observe --observe-live
python setup_and_run.py --observe --observe-watch 30
python observe.py --json
python observe.py --write-budgets   # create observe_budgets.json if missing
```

Writes `detached_parallel/OBSERVE_SNAPSHOT.json`. Estimated spend is **heuristic** (faults × planning $/ep), not live provider billing — confirm in OpenAI/Mistral dashboards.

## Dual-provider smoke (`--smoke`)

Small connectivity test before a full teacher run:

- Spins **2 parallel detached** Daytona sandboxes
- Sandbox A → **OpenAI** (`OPENAI_API_KEY` / `OPENAI_BASE_URL` / `OPENAI_MODEL`)
- Sandbox B → **Mistral** (`MISTRAL_API_KEY` / `MISTRAL_BASE_URL` / `MISTRAL_MODEL`)
- Each runs `start_k8s.sh` **then** applies the `prod-app` / `web-api` baseline
- Asserts **Ready + HTTP 200** on NodePort `30080`
- **No** fault inject, **no** LLM episode

`start_k8s.sh` alone only makes the k3s **node** Ready. Teacher/pilot/inject-validate paths re-apply baseline **per fault** (reset → apply → wait → inject).

```bash
# Keep sandboxes after the check (default)
python setup_and_run.py --smoke --yes
# or
python parallel_runner.py --mode smoke --yes

# Tear down both sandboxes after the check
python setup_and_run.py --smoke --yes --delete-sandbox
python parallel_runner.py --mode smoke --yes --delete-sandboxes
```

Outputs:

| Path | What |
|------|------|
| `last_smoke.json` | Pass/fail + sandbox ids + models |
| `parallel_reports/smoke_openai_mistral.json` | Same report under reports/ |
| `last_parallel_detach.json` | Written when sandboxes are **kept** (for `--status-parallel`) |

---

## End-to-end: 100 parallel teacher sandboxes

```bash
# 0) Optional: smoke OpenAI + Mistral first
python setup_and_run.py --smoke --yes --delete-sandbox

# 1) Launch (disjoint shards; survives closing the laptop)
python setup_and_run.py --mode 3 --catalog gym --yes --openai \
  --parallel-sandboxes 100 --detach

# Or split providers while sharding:
python setup_and_run.py --mode 3 --catalog gym --yes \
  --route openai:1-60 --route mistral:61-100 \
  --parallel-sandboxes 10 --detach

# 2) Bulk status (all sandboxes)
python setup_and_run.py --yes --status-parallel
# → gym/detached_parallel/STATUS_SUMMARY.json + console table

# 3) Bulk fetch when done (episodes + SFT merge)
python setup_and_run.py --yes --fetch-parallel --delete-sandbox
# → gym/detached_parallel/wNNN_<id>/episode_*.json
# → ft-gemma-k8s/sft/sft_traces.jsonl   (verified teacher only)
```

State files written at launch:

| File | Meaning |
|------|---------|
| `last_smoke.json` | Last dual-provider smoke result |
| `last_parallel_detach.json` | All sandbox ids + shards for one parallel launch (also smoke-keep) |
| `last_provider_routes.json` | Same, when using `--route` + `--parallel-sandboxes` |
| `last_detach.json` | Last **single** detached sandbox only |

---

## `.env` setup

Single file: **repo-root** `halo-private/.env` (not `gym/.env`).  
Template of gym-related keys: `ft-gemma-k8s/gym/.env.example`.

### Required infra

| Variable | Purpose |
|----------|---------|
| `DAYTONA_API_KEY` | Daytona Cloud |
| `WHITECIRCLE_API_KEY` | White Circle events |
| `WHITECIRCLE_ENVIRONMENT_ID` | WC environment |
| `WHITECIRCLE_REGION` | Default `us` |

White Circle guardrails (policies + metric + condition) — sync after edits:

```powershell
.\.venv\Scripts\python.exe ft-gemma-k8s\gym\setup_whitecircle.py
```

Agent events tag `metadata.halo.product=k8s-sre` so condition `halo-k8s-runs` attaches. Policies cover destructive kubectl, UID preservation, false FIXED, repair-before-FIXED, tool args, and reasoning bypass.

Do **not** set `DAYTONA_API_URL` (SDK 2.x defaults to Daytona Cloud).

### LLM providers

| Provider | Flag | Key | Base URL | Model |
|----------|------|-----|----------|-------|
| OpenRouter (default) | `--openrouter` | `OPENROUTER_API_KEY` | `API_BASE_URL` | `MODEL_NAME` |
| OpenAI | `--openai` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` | `OPENAI_MODEL` |
| Mistral | `--mistral` | `MISTRAL_API_KEY` | `MISTRAL_BASE_URL` | `MISTRAL_MODEL` |

`--smoke` needs **both** OpenAI and Mistral blocks filled in.

Optional CLI overrides (`--api-key`, `--base-url`, `--model`) apply only for a **single** provider or a **single** `--route`. Multi-`--route` always reads each provider’s own `.env` keys so keys never cross.

---

## Where traces / reports land (for SFT)

| Path | What |
|------|------|
| `ft-gemma-k8s/sft/sft_traces.jsonl` | **SFT-ready** JSONL. Teacher episodes with `sft_candidate` (success + reward ≥ 1). Appended on attached runs and on `--fetch` / `--fetch-parallel`. |
| `gym/detached_parallel/wNNN_<id>/episode_*.json` | Raw per-fault payloads after bulk fetch |
| `gym/detached_parallel/FETCH_SUMMARY.json` | Bulk fetch ok/fail counts |
| `gym/detached_parallel/STATUS_SUMMARY.json` | Bulk status snapshot |
| `gym/last_smoke.json` | Dual-provider smoke result |
| `gym/parallel_reports/smoke_openai_mistral.json` | Smoke report copy |
| `gym/last_run_teacher_<fault>.json` | Per-episode mirror after fetch |
| `gym/last_suite_teacher.json` | Suite pass/fail summary (not full trajectories) |
| Inside sandbox: `/tmp/halo_suite/episode_*.json` | Live until you fetch |

Do **not** train on **eval** (`faults/eval/`) holdout traces. Use **gym** teacher runs for SFT.

---

## `setup_and_run.py` — all flags

### Modes

| Flag | Meaning |
|------|---------|
| `--mode 1` | Build Daytona snapshot |
| `--mode 2` | Baseline suite |
| `--mode 3` | Teacher suite (SFT candidates when verified) |
| `--smoke` | 2 parallel detached sandboxes (OpenAI + Mistral); baseline Ready + HTTP 200; no fault / no LLM |
| `--tui` | Simple interactive control panel (`tui.py`) |
| `--pilot` | Teacher on gym **hard**, first N faults (default 5), default `--openai --detach` |
| `--pilot-count N` | With `--pilot`: how many hard faults (default 5) |
| `--full-split` | 20 hard → OpenAI; 50 mid + 30 hard (=80) → Mistral DeepSeek; teacher + detach |
| `--observe` | CLI dashboard: smoke, sandboxes, progress, SFT counts, budget estimates |
| `--observe-live` | With `--observe`: live-probe all tracked Daytona sandboxes |
| `--observe-watch SEC` | With `--observe`: refresh every SEC seconds |
| *(omit)* | Interactive mode menu (unless `--yes` / provider / `--route` / `--smoke` / `--pilot` / `--tui`) |

### Catalog

| Flag | Meaning |
|------|---------|
| `--catalog eval` | Frozen 30 eval faults |
| `--catalog gym` | 100 train faults (50 mid + 50 hard) |
| `--catalog auto` | eval for mode 2, gym for mode 3 (default) |

### Difficulty filters

Default = all scenarios in the selected catalog.

| Flag | Meaning |
|------|---------|
| `--easy` / `--mid` / `--hard` / `--insane` | Include that tier (combinable) |
| `--only mid` | Single tier |
| `--from hard` | That tier and harder (e.g. hard + insane) |

### Detach / status / fetch (single sandbox)

| Flag | Meaning |
|------|---------|
| `--detach` | Run suite in sandbox with nohup; host exits |
| `--status` | Status of one detached suite (`last_detach.json` or `--sandbox-id`) |
| `--fetch` | Download one sandbox’s report/episodes |
| `--sandbox-id ID` | Target sandbox for `--status` / `--fetch` |
| `--delete-sandbox` | Delete after `--fetch` / `--fetch-parallel` / `--smoke` |

```bash
python setup_and_run.py --status
python setup_and_run.py --fetch --delete-sandbox
```

### Parallel status / fetch (all sandboxes)

| Flag | Meaning |
|------|---------|
| `--status-parallel` | Probe **all** ids from `last_parallel_detach.json` / `last_provider_routes.json` |
| `--fetch-parallel` | Download **all** those sandboxes into `detached_parallel/` and merge SFT |

```bash
python setup_and_run.py --yes --status-parallel
python setup_and_run.py --yes --fetch-parallel --delete-sandbox
```

### Parallel launch

| Flag | Meaning |
|------|---------|
| `--parallel-sandboxes N` | Split selected faults across N Daytona sandboxes (disjoint shards) |

Requires `--detach` for suite runs:

```bash
python setup_and_run.py --mode 3 --catalog gym --yes --openai \
  --parallel-sandboxes 100 --detach
```

### LLM provider

| Flag | Meaning |
|------|---------|
| `--yes` / `-y` | Non-interactive; keys must exist in `.env` |
| `--openai` | Use OpenAI (`OPENAI_*`) |
| `--mistral` | Use Mistral (`MISTRAL_*`) |
| `--openrouter` | Use OpenRouter (default if no provider flag) |
| `--model ID` | Override model |
| `--base-url URL` | Override OpenAI-compatible base URL |
| `--api-key KEY` | Override API key |
| `--fault-from N` | 1-based start index into ordered catalog (inclusive) |
| `--fault-to N` | 1-based end index (inclusive) |
| `--route SPEC` | Repeatable `provider:start-end` |

#### Ranges and routes

Indices are **1-based** over the ordered fault list **after** difficulty filters.

```bash
python setup_and_run.py --mode 3 --catalog gym --yes --openai \
  --fault-from 1 --fault-to 60 --detach

python setup_and_run.py --mode 3 --catalog gym --yes --mistral \
  --fault-from 61 --fault-to 100 --detach

python setup_and_run.py --mode 3 --catalog gym --yes \
  --route openai:1-60 --route mistral:61-100 --detach
```

`--route` format: `openai:1-60`, `mistral:61-100`, `openrouter:1-30`. Overlaps error out. Multi-route jobs run sequentially (each with that provider’s env); with `--parallel-sandboxes`, **each** route is sharded across N sandboxes.

---

## `parallel_runner.py` — all flags

Same provider / route flags as `setup_and_run.py`.

| Flag | Meaning |
|------|---------|
| `--catalog eval\|gym` | Fault set |
| `--sandboxes N` | Parallel sandbox count (default 10) |
| `--mode inject-validate` | baseline → inject → assert broken (**no LLM**) |
| `--mode suite-detach` | Detached baseline/teacher per shard |
| `--mode smoke` | 2 sandboxes: OpenAI + Mistral; baseline Ready + HTTP 200 |
| `--mode status` | Bulk status of all parallel detached sandboxes |
| `--mode fetch` | Bulk download + optional SFT merge |
| `--suite-mode 2\|3` | For suite-detach: baseline or teacher |
| `--max-faults N` | Cap faults for a faster partial run (0 = all) |
| `--keep-sandboxes` | Keep sandboxes after inject-validate |
| `--delete-sandboxes` | Delete after `--mode fetch` or `--mode smoke` |
| `--fetch-workers N` | Parallel probe/download workers (default 8; also used by status) |
| `--no-merge-sft` | Fetch episodes but do not append `sft/sft_traces.jsonl` |
| `--state-file PATH` | Optional path to detach state JSON (default auto-detect) |
| `--mid` / `--hard` | Difficulty filter |

### Examples

```bash
# Dual-provider smoke
python parallel_runner.py --mode smoke --yes
python parallel_runner.py --mode smoke --yes --delete-sandboxes

# Validate all gym injects across 10 sandboxes
python parallel_runner.py --catalog gym --sandboxes 10 --mode inject-validate

# Teacher: 100 disjoint sandboxes
python parallel_runner.py --catalog gym --sandboxes 100 --mode suite-detach \
  --suite-mode 3 --yes --openai

# Teacher with provider split
python parallel_runner.py --catalog gym --sandboxes 10 --mode suite-detach \
  --suite-mode 3 --yes --route openai:1-60 --route mistral:61-100

# Bulk status / fetch
python parallel_runner.py --mode status --yes --fetch-workers 16
python parallel_runner.py --mode fetch --yes --delete-sandboxes --fetch-workers 16
```

Inject-validate / smoke reports: `parallel_reports/`. Detach state: `last_parallel_detach.json` / `last_provider_routes.json`.

---

## Layout

```
ft-gemma-k8s/
  sft/
    sft_traces.jsonl          # SFT dataset (verified teacher)
  gym/
    setup_and_run.py          # main host CLI
    parallel_runner.py        # smoke / validate / suite / status / fetch
    observe.py                # CLI observability dashboard
    observe_budgets.json      # credit ceilings for observe estimates
    providers.py              # .env + --openai/--mistral/--route
    .env.example
    .env                      # local secrets (gitignored)
    last_smoke.json
    last_detach.json
    last_parallel_detach.json
    last_provider_routes.json
    detached_parallel/        # bulk status + fetched episodes + OBSERVE_SNAPSHOT.json
    parallel_reports/         # inject-validate + smoke summaries
    faults/
      eval/                   # frozen 30 (holdout — do not train)
      gym/                    # 100 mid+hard teacher injects
      utils/
    snapshot/                 # image scripts (sandbox_agent, suite_runner, …)
```

---

## Common recipes

**Snapshot once**

```bash
python setup_and_run.py --mode 1 --yes
```

**Smoke OpenAI + Mistral (Ready + HTTP 200)**

```bash
python setup_and_run.py --smoke --yes
python setup_and_run.py --smoke --yes --delete-sandbox
```

**5-hard OpenAI pilot + observe**

```bash
python setup_and_run.py --pilot --yes
python setup_and_run.py --observe --observe-watch 30
python setup_and_run.py --fetch --delete-sandbox
```

**Eval baseline, hard only**

```bash
python setup_and_run.py --mode 2 --catalog eval --hard --yes --openrouter --detach
```

**Full gym teacher on OpenAI (single sandbox)**

```bash
python setup_and_run.py --mode 3 --catalog gym --yes --openai --detach
```

**100 parallel gym teacher sandboxes → status → fetch → SFT**

```bash
python setup_and_run.py --mode 3 --catalog gym --yes --openai \
  --parallel-sandboxes 100 --detach

python setup_and_run.py --yes --status-parallel
python setup_and_run.py --yes --fetch-parallel --delete-sandbox
# train on: ../sft/sft_traces.jsonl
```

**OpenAI 1–60 + Mistral 61–100, 10 parallel sandboxes per route**

```bash
python setup_and_run.py --mode 3 --catalog gym --yes \
  --route openai:1-60 --route mistral:61-100 \
  --parallel-sandboxes 10 --detach
```
