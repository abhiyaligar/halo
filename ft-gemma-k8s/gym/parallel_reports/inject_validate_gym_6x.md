# Parallel inject validation report

- Catalog: `gym`
- Sandboxes used: **6** (requested 6)
- Faults: **6**
- Passed: **6** / Failed: **0**
- Elapsed: 237.4s
- Disjoint shards: **True**
- First fault per sandbox: `hard_g51_egress_dns_and_ingress_deny`, `hard_g52_netpol_namespace_selector_trap`, `hard_g70_limitrange_min_memory`, `hard_g76_two_netpols_deny`, `hard_g95_networkpolicy_ipblock_deny`, `hard_g99_label_and_netpol_mismatch`

## Per-sandbox

### Worker 0 — sandbox `94122091-6abb-4375-8a6c-d364d6abf3fd` (pass 1/1)
- Faults: `hard_g51_egress_dns_and_ingress_deny`
- **PASS** `hard_g51_egress_dns_and_ingress_deny` 

### Worker 1 — sandbox `2d37c4be-ce90-4f0c-b26a-f49b3b12f2d0` (pass 1/1)
- Faults: `hard_g52_netpol_namespace_selector_trap`
- **PASS** `hard_g52_netpol_namespace_selector_trap` 

### Worker 2 — sandbox `0d31f82f-a716-4efc-b34c-f6c03b994441` (pass 1/1)
- Faults: `hard_g70_limitrange_min_memory`
- **PASS** `hard_g70_limitrange_min_memory` 

### Worker 3 — sandbox `24adf4db-7781-4fc0-a9c2-22cf20487e4b` (pass 1/1)
- Faults: `hard_g76_two_netpols_deny`
- **PASS** `hard_g76_two_netpols_deny` 

### Worker 4 — sandbox `0a49736e-a075-4aad-955a-e90dc791ec1e` (pass 1/1)
- Faults: `hard_g95_networkpolicy_ipblock_deny`
- **PASS** `hard_g95_networkpolicy_ipblock_deny` 

### Worker 5 — sandbox `08a76ac1-4e4e-46f7-bd51-70e29ff2bc88` (pass 1/1)
- Faults: `hard_g99_label_and_netpol_mismatch`
- **PASS** `hard_g99_label_and_netpol_mismatch` 

