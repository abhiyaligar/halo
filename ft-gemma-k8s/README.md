# ft-gemma K8s SRE

```
ft-gemma-k8s/
  gym/     # runnable Daytona gym
  base/    # base-eval summaries (10/30)
  sft/     # teacher traces later
  docs/    # notes
```

```bash
# from halo-private/
.\.venv\Scripts\pip install -r ft-gemma-k8s\gym\requirements.txt
.\.venv\Scripts\python ft-gemma-k8s\gym\setup_and_run.py --mode 2
```

Copy `gym/.env.example` → `gym/.env`.
