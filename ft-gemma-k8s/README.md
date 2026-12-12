# ft-gemma K8s SRE

```
ft-gemma-k8s/
  gym/     # Daytona host CLI, faults, parallel runner
  base/    # base-eval summaries
  sft/     # teacher traces → sft_traces.jsonl
  docs/    # notes
```

Full CLI / `.env` / smoke / parallel docs: **[`gym/README.md`](./gym/README.md)**.

```bash
# from halo-private/
.\.venv\Scripts\pip install -r ft-gemma-k8s\gym\requirements.txt
# fill keys in repo-root .env (see ft-gemma-k8s/gym/.env.example for gym keys)
# DAYTONA_*, WHITECIRCLE_*, OPENAI_*, MISTRAL_*, MODEL_NAME, API_BASE_URL, …

# Snapshot once
.\.venv\Scripts\python.exe ft-gemma-k8s\gym\setup_and_run.py --mode 1 --yes

# Simple interactive panel
.\.venv\Scripts\python.exe ft-gemma-k8s\gym\tui.py

# Dual-provider smoke (2 sandboxes: OpenAI + Mistral → Ready + HTTP 200)
.\.venv\Scripts\python.exe ft-gemma-k8s\gym\setup_and_run.py --smoke --yes

# 5-hard OpenAI pilot + observability
.\.venv\Scripts\python.exe ft-gemma-k8s\gym\setup_and_run.py --pilot --yes
.\.venv\Scripts\python.exe ft-gemma-k8s\gym\setup_and_run.py --observe --observe-live

# Teacher suite example
.\.venv\Scripts\python.exe ft-gemma-k8s\gym\setup_and_run.py --mode 3 --catalog gym --yes --openai --detach
```
