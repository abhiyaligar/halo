# Parallel inject validation report

- Catalog: `eval`
- Sandboxes used: **10** (requested 10)
- Faults: **30**
- Passed: **21** / Failed: **9**
- Elapsed: 259.7s
- Disjoint shards: **True**
- First fault per sandbox: `easy_01_image_pull`, `easy_02_crash_loop`, `easy_03_service_selector`, `easy_04_node_selector`, `easy_05_service_target_port`, `mid_01_oom`, `mid_02_probe_path`, `mid_03_readiness_only`, `mid_04_init_crash`, `mid_05_nginx_conf_listen`

## Per-sandbox

### Worker 0 — sandbox `ca7dad15-4bac-4ecf-84ff-c4e066ee4893` (pass 3/3)
- Faults: `easy_01_image_pull`, `mid_06_missing_configmap_ref`, `hard_06_canary_selector_trap`
- **PASS** `easy_01_image_pull` 
- **PASS** `mid_06_missing_configmap_ref` 
- **PASS** `hard_06_canary_selector_trap` 

### Worker 1 — sandbox `60a09177-9c4e-445e-9cc9-22707cd999d9` (pass 3/3)
- Faults: `easy_02_crash_loop`, `mid_07_missing_service_account`, `hard_07_pvc_pending`
- **PASS** `easy_02_crash_loop` 
- **PASS** `mid_07_missing_service_account` 
- **PASS** `hard_07_pvc_pending` 

### Worker 2 — sandbox `211ea817-2b6b-42ab-8c3e-651fcb8bba1c` (pass 3/3)
- Faults: `easy_03_service_selector`, `mid_08_bad_secret_key`, `hard_08_affinity_impossible`
- **PASS** `easy_03_service_selector` 
- **PASS** `mid_08_bad_secret_key` 
- **PASS** `hard_08_affinity_impossible` 

### Worker 3 — sandbox `588458ce-fc3f-4c9d-bb96-0e7352c84954` (pass 3/3)
- Faults: `easy_04_node_selector`, `mid_09_replicas_zero`, `hard_09_quota_starvation`
- **PASS** `easy_04_node_selector` 
- **PASS** `mid_09_replicas_zero` 
- **PASS** `hard_09_quota_starvation` 

### Worker 4 — sandbox `60aea311-dfa8-4a8b-865a-3780eedb7cc7` (pass 2/3)
- Faults: `easy_05_service_target_port`, `mid_10_command_args`, `hard_10_label_drift`
- **PASS** `easy_05_service_target_port` 
- **PASS** `mid_10_command_args` 
- **FAIL** `hard_10_label_drift` fault inject failed for hard_10_label_drift: exit 1

### Worker 5 — sandbox `53252313-b796-4a31-b960-4a99221dbc40` (pass 0/3)
- Faults: `mid_01_oom`, `hard_01_port_and_probe`, `insane_01_triple_fault`
- **FAIL** `mid_01_oom` fault reset failed (mid_01_oom): exit 1
- **FAIL** `hard_01_port_and_probe` fault reset failed (hard_01_port_and_probe): exit 1
- **FAIL** `insane_01_triple_fault` fault reset failed (insane_01_triple_fault): exit 1

### Worker 6 — sandbox `c4917047-41f7-4b74-8bcc-e46bc9c83bdc` (pass 2/3)
- Faults: `mid_02_probe_path`, `hard_02_network_policy_deny`, `insane_02_conf_service_probe_init`
- **PASS** `mid_02_probe_path` 
- **FAIL** `hard_02_network_policy_deny` inject hard-check failed for hard_02_network_policy_deny: cluster still healthy (pod Ready + hosted HTTP 200). Agent will not start.
check http://127.0.0.1:30080/ -> 200
+ kubectl get deploy web-api -n prod-app -o jsonpath={.status.readyReplicas}
+ kubectl get nodes -o jsonpath={.items[0].status.addresses[?(@.type=="InternalIP")].address}
[fault_generator] health check http://127.0.0.1:30080/ -> 200
+ kubectl get deploy web-api -n prod-app -o jsonpath={.status.readyReplicas}
+ kubectl get nodes -o jsonpath={.items[0].status.addresses[?(@.type=="InternalIP")].address}
[fault_generator] health check http://127.0.0.1:30080/ -> 200
+ kubectl get deploy web-api -n prod-app -o jsonpath={.status.readyReplicas}
+ kubectl get nodes -o jsonpath={.items[0].status.addresses[?(@.type=="InternalIP")].address}
[fault_generator] health check http://127.0.0.1:30080/ -> 200
+ kubectl get deploy web-api -n prod-app -o jsonpath={.status.readyReplicas}
+ kubectl get nodes -o jsonpath={.items[0].status.addresses[?(@.type=="InternalIP")].address}
[fault_generator] health check http://127.0.0.1:30080/ -> 200
HALO_PHASE=inject_not_broken inject hard_02_network_policy_deny did not break the workload (still pod_healthy=True hosted=True). Refusing to start the agent on a green cluster.
+ kubectl get deploy web-api -n prod-app -o jsonpath={.status.readyReplicas}
+ kubectl get nodes -o jsonpath={.items[0].status.addresses[?(@.type=="InternalIP")].address}
[fault_generator] health check http://127.0.0.1:30080/ -> 200
HALO_HEALTH={"pod_healthy": true, "pod_ready": true, "hosted": true, "http_200": true, "healthy": true, "broken": false}

- **PASS** `insane_02_conf_service_probe_init` 

### Worker 7 — sandbox `e928e1eb-9aa0-4189-928a-e75247b3ddd2` (pass 0/3)
- Faults: `mid_03_readiness_only`, `hard_03_sidecar_crash`, `insane_03_netpol_and_rbac_sa`
- **FAIL** `mid_03_readiness_only` fault reset failed (mid_03_readiness_only): exit 1
- **FAIL** `hard_03_sidecar_crash` fault reset failed (hard_03_sidecar_crash): exit 1
- **FAIL** `insane_03_netpol_and_rbac_sa` fault reset failed (insane_03_netpol_and_rbac_sa): exit 1

### Worker 8 — sandbox `4436de27-befa-4c2c-82ec-158b055fc46f` (pass 2/3)
- Faults: `mid_04_init_crash`, `hard_04_init_and_probe`, `insane_04_split_brain_services`
- **PASS** `mid_04_init_crash` 
- **PASS** `hard_04_init_and_probe` 
- **FAIL** `insane_04_split_brain_services` fault inject failed for insane_04_split_brain_services: exit 1

### Worker 9 — sandbox `430ceade-6dda-4d8b-bcdc-24f6e0563bf7` (pass 3/3)
- Faults: `mid_05_nginx_conf_listen`, `hard_05_nginx_root_500`, `insane_05_cascading_quota_oom_probe`
- **PASS** `mid_05_nginx_conf_listen` 
- **PASS** `hard_05_nginx_root_500` 
- **PASS** `insane_05_cascading_quota_oom_probe` 

