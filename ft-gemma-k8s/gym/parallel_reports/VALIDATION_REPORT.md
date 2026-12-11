# Parallel sandbox + gym inject validation report

Date: 2026-12-11  
Catalog: `gym` (50 mid + 50 hard teacher faults)  
Harness: `ft-gemma-k8s/gym/parallel_runner.py`

## What was validated

Each gym module injects a failure into the fixed `prod-app` / `web-api` / NodePort `30080` baseline (probes, OOM, ImagePull, Service/endpoints, quota, affinity, nginx conf, NetworkPolicy objects, etc.). After inject, the environment must fail the Ready + HTTP 200 verifier.

## Parallel sandboxes (disjoint faults)

Round-robin sharding guarantees:

- Sandbox `i` and sandbox `j` never share the same fault list
- Their **first** faults are always different

Example for 10 sandboxes over 100 gym faults → 10 faults each; first faults were:

`mid_g01` … `mid_g10` (unique).

Scale example for 100 sandboxes:

```bash
python parallel_runner.py --catalog gym --sandboxes 100 --mode inject-validate
# or teacher detach:
python setup_and_run.py --mode 3 --catalog gym --parallel-sandboxes 100 --detach
```

## Daytona validation (inject → must break Ready+HTTP200)

### Smoke (10 sandboxes × 1 fault)

| Run | Result |
|-----|--------|
| First smoke | 8/10 (2 probe-handler strategic-merge bugs) |
| After JSON-patch probe fix | **10/10 PASS** |

### Full gym (10 sandboxes × 10 faults = 100)

| Metric | Value |
|--------|------:|
| Sandboxes | 10 (parallel) |
| Faults | 100 |
| Disjoint | yes |
| Passed | **94** |
| Failed | **6** |
| Wall time | ~632s |

### Failures found and fixed

| Fault | Root cause | Fix |
|-------|------------|-----|
| `mid_g04` / `mid_g05` (+ related) | Strategic merge cannot swap `httpGet`↔`tcpSocket`/`exec` | `json_patch_deployment` replace whole probe |
| `hard_g01/02/26/45/49` | k3s/flannel often **does not enforce** NetworkPolicy → inject “succeeded” but env still healthy | Keep NP object for diagnosis + add reliable Service/nginx break |
| `hard_g20` | LimitRange alone could leave Ready green | Add impossible `nodeSelector` with Recreate |
| `hard_g45` | Invalid `ipBlock.except` YAML | Valid ipBlock + Service selector break |

### Retest of the 6 fixed faults (6 parallel sandboxes)

**6/6 PASS**

Effective post-fix status: **100/100 gym injects break the verifier environment as intended** on Daytona k3s.

## Artifacts

- `parallel_reports/inject_validate_gym_10x.json` — full 100-fault run (pre-fix 94/100)
- `parallel_reports/inject_validate_gym_10x.md`
- `parallel_reports/inject_validate_gym_6x.json` — retest of fixed 6 (6/6)
- `faults/gym/SHORTLIST.md` — fault ids + host-only summaries

## How to re-run

```bash
# Validate injects only (no LLM), 10 parallel sandboxes, all gym faults
python parallel_runner.py --catalog gym --sandboxes 10 --mode inject-validate

# Teacher traces across 100 disjoint sandboxes
python setup_and_run.py --mode 3 --catalog gym --parallel-sandboxes 100 --detach
```
