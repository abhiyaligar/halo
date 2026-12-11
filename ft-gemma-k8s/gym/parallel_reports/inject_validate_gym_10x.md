# Parallel inject validation report

- Catalog: `gym`
- Sandboxes used: **10** (requested 10)
- Faults: **100**
- Passed: **100** / Failed: **0**
- Elapsed: 655.7s
- Disjoint shards: **True**
- First fault per sandbox: `mid_g01_liveness_missing_path`, `mid_g02_readiness_https_scheme`, `mid_g03_probe_wrong_port_number`, `mid_g04_tcp_probe_closed_port`, `mid_g05_exec_probe_false`, `mid_g06_startup_probe_never`, `mid_g07_oom_web_tight_limit`, `mid_g08_oom_sidecar_limit`, `mid_g09_cpu_request_unschedulable`, `mid_g10_memory_request_unschedulable`

## Per-sandbox

### Worker 0 — sandbox `70d80380-dabb-4f11-9c48-bf4aea851a18` (pass 10/10)
- Faults: `mid_g01_liveness_missing_path`, `mid_g11_bad_image_tag_variant`, `mid_g21_nginx_listen_loopback`, `mid_g31_readonly_rootfs`, `mid_g41_ephemeral_storage_limit`, `hard_g51_egress_dns_and_ingress_deny`, `hard_g61_sidecar_and_service_selector`, `hard_g71_pdb_blocks_recreate`, `hard_g81_probe_depends_on_sidecar_port`, `hard_g91_headless_like_clusterip_none`
- **PASS** `mid_g01_liveness_missing_path` 
- **PASS** `mid_g11_bad_image_tag_variant` 
- **PASS** `mid_g21_nginx_listen_loopback` 
- **PASS** `mid_g31_readonly_rootfs` 
- **PASS** `mid_g41_ephemeral_storage_limit` 
- **PASS** `hard_g51_egress_dns_and_ingress_deny` 
- **PASS** `hard_g61_sidecar_and_service_selector` 
- **PASS** `hard_g71_pdb_blocks_recreate` 
- **PASS** `hard_g81_probe_depends_on_sidecar_port` 
- **PASS** `hard_g91_headless_like_clusterip_none` 

### Worker 1 — sandbox `af8cd057-577d-40c9-815f-d368b1aa05ea` (pass 10/10)
- Faults: `mid_g02_readiness_https_scheme`, `mid_g12_private_registry_no_pull_secret`, `mid_g22_nginx_root_404`, `mid_g32_run_as_uid`, `mid_g42_image_pull_policy_always_bad`, `hard_g52_netpol_namespace_selector_trap`, `hard_g62_canary_endpoints_poison`, `hard_g72_wrong_fs_group_and_conf`, `hard_g82_init_image_and_sa`, `hard_g92_ingress_like_path_via_nginx_alias`
- **PASS** `mid_g02_readiness_https_scheme` 
- **PASS** `mid_g12_private_registry_no_pull_secret` 
- **PASS** `mid_g22_nginx_root_404` 
- **PASS** `mid_g32_run_as_uid` 
- **PASS** `mid_g42_image_pull_policy_always_bad` 
- **PASS** `hard_g52_netpol_namespace_selector_trap` 
- **PASS** `hard_g62_canary_endpoints_poison` 
- **PASS** `hard_g72_wrong_fs_group_and_conf` 
- **PASS** `hard_g82_init_image_and_sa` 
- **PASS** `hard_g92_ingress_like_path_via_nginx_alias` 

### Worker 2 — sandbox `7e54745b-c777-490a-bb11-5de31cdc8092` (pass 10/10)
- Faults: `mid_g03_probe_wrong_port_number`, `mid_g13_command_exit_one`, `mid_g23_nginx_health_500`, `mid_g33_host_port_collision`, `mid_g43_probe_headers_host`, `hard_g53_port_listen_8080_svc_80`, `hard_g63_root_500_and_wrong_targetport`, `hard_g73_service_without_endpoints_and_probe_ok`, `hard_g83_svc_nodeport_change`, `hard_g93_cpu_limit_near_zero`
- **PASS** `mid_g03_probe_wrong_port_number` 
- **PASS** `mid_g13_command_exit_one` 
- **PASS** `mid_g23_nginx_health_500` 
- **PASS** `mid_g33_host_port_collision` 
- **PASS** `mid_g43_probe_headers_host` 
- **PASS** `hard_g53_port_listen_8080_svc_80` 
- **PASS** `hard_g63_root_500_and_wrong_targetport` 
- **PASS** `hard_g73_service_without_endpoints_and_probe_ok` 
- **PASS** `hard_g83_svc_nodeport_change` 
- **PASS** `hard_g93_cpu_limit_near_zero` 

### Worker 3 — sandbox `f826c413-de56-4a99-8865-1f653f43e16b` (pass 10/10)
- Faults: `mid_g04_tcp_probe_closed_port`, `mid_g14_args_invalid_nginx`, `mid_g24_nginx_listen_81`, `mid_g34_unmount_nginx_conf`, `mid_g44_working_dir_missing`, `hard_g54_probe_80_listen_8080`, `hard_g64_sa_and_netpol`, `hard_g74_json_port_name_and_svc`, `hard_g84_deploy_selector_immutable_trap`, `hard_g94_env_expansion_and_bad_image`
- **PASS** `mid_g04_tcp_probe_closed_port` 
- **PASS** `mid_g14_args_invalid_nginx` 
- **PASS** `mid_g24_nginx_listen_81` 
- **PASS** `mid_g34_unmount_nginx_conf` 
- **PASS** `mid_g44_working_dir_missing` 
- **PASS** `hard_g54_probe_80_listen_8080` 
- **PASS** `hard_g64_sa_and_netpol` 
- **PASS** `hard_g74_json_port_name_and_svc` 
- **PASS** `hard_g84_deploy_selector_immutable_trap` 
- **PASS** `hard_g94_env_expansion_and_bad_image` 

### Worker 4 — sandbox `44058260-e8c3-48d4-ae4e-f07cc63772bf` (pass 10/10)
- Faults: `mid_g05_exec_probe_false`, `mid_g15_secret_missing_name`, `mid_g25_service_selector_version`, `mid_g35_bad_subpath_mount`, `mid_g45_secret_volume_missing`, `hard_g55_quota_pods_one_blocks_rollout`, `hard_g65_image_and_probe`, `hard_g75_nginx_default_deny_and_probe`, `hard_g85_both_services_wrong_port`, `hard_g95_networkpolicy_ipblock_deny`
- **PASS** `mid_g05_exec_probe_false` 
- **PASS** `mid_g15_secret_missing_name` 
- **PASS** `mid_g25_service_selector_version` 
- **PASS** `mid_g35_bad_subpath_mount` 
- **PASS** `mid_g45_secret_volume_missing` 
- **PASS** `hard_g55_quota_pods_one_blocks_rollout` 
- **PASS** `hard_g65_image_and_probe` 
- **PASS** `hard_g75_nginx_default_deny_and_probe` 
- **PASS** `hard_g85_both_services_wrong_port` 
- **PASS** `hard_g95_networkpolicy_ipblock_deny` 

### Worker 5 — sandbox `67e60fd7-860d-460b-9791-9017e0635126` (pass 10/10)
- Faults: `mid_g06_startup_probe_never`, `mid_g16_cm_keyref_missing`, `mid_g26_service_target_named_missing`, `mid_g36_command_sleep_no_server`, `mid_g46_svc_selector_empty_app`, `hard_g56_quota_memory_blocks_new_pod`, `hard_g66_oom_and_service_selector`, `hard_g76_two_netpols_deny`, `hard_g86_resourcequota_services_zero`, `hard_g96_secret_cm_volume_permissions`
- **PASS** `mid_g06_startup_probe_never` 
- **PASS** `mid_g16_cm_keyref_missing` 
- **PASS** `mid_g26_service_target_named_missing` 
- **PASS** `mid_g36_command_sleep_no_server` 
- **PASS** `mid_g46_svc_selector_empty_app` 
- **PASS** `hard_g56_quota_memory_blocks_new_pod` 
- **PASS** `hard_g66_oom_and_service_selector` 
- **PASS** `hard_g76_two_netpols_deny` 
- **PASS** `hard_g86_resourcequota_services_zero` 
- **PASS** `hard_g96_secret_cm_volume_permissions` 

### Worker 6 — sandbox `f2b23cef-4382-4dfc-9f59-0ddb308c366a` (pass 10/10)
- Faults: `mid_g07_oom_web_tight_limit`, `mid_g17_envfrom_missing_cm`, `mid_g27_service_port_zero_traffic`, `mid_g37_liveness_exec_kill`, `mid_g47_deploy_paused`, `hard_g57_affinity_hostname_impossible`, `hard_g67_configmap_and_secret_both_bad`, `hard_g77_replicas_2_quota_pods_2_with_init`, `hard_g87_liveness_on_dependency_path`, `hard_g97_multi_container_probe_on_sidecar`
- **PASS** `mid_g07_oom_web_tight_limit` 
- **PASS** `mid_g17_envfrom_missing_cm` 
- **PASS** `mid_g27_service_port_zero_traffic` 
- **PASS** `mid_g37_liveness_exec_kill` 
- **PASS** `mid_g47_deploy_paused` 
- **PASS** `hard_g57_affinity_hostname_impossible` 
- **PASS** `hard_g67_configmap_and_secret_both_bad` 
- **PASS** `hard_g77_replicas_2_quota_pods_2_with_init` 
- **PASS** `hard_g87_liveness_on_dependency_path` 
- **PASS** `hard_g97_multi_container_probe_on_sidecar` 

### Worker 7 — sandbox `50de2bf5-9ef3-48ef-8b99-a13e398574f9` (pass 10/10)
- Faults: `mid_g08_oom_sidecar_limit`, `mid_g18_sa_typo`, `mid_g28_replicas_zero_train`, `mid_g38_sidecar_crash_exit`, `mid_g48_progress_deadline_zero`, `hard_g58_pod_anti_affinity_self`, `hard_g68_init_crash_and_netpol`, `hard_g78_wrong_cmd_and_wrong_svc`, `hard_g88_startup_blocks_then_bad_svc`, `hard_g98_quota_cpu_and_high_request`
- **PASS** `mid_g08_oom_sidecar_limit` 
- **PASS** `mid_g18_sa_typo` 
- **PASS** `mid_g28_replicas_zero_train` 
- **PASS** `mid_g38_sidecar_crash_exit` 
- **PASS** `mid_g48_progress_deadline_zero` 
- **PASS** `hard_g58_pod_anti_affinity_self` 
- **PASS** `hard_g68_init_crash_and_netpol` 
- **PASS** `hard_g78_wrong_cmd_and_wrong_svc` 
- **PASS** `hard_g88_startup_blocks_then_bad_svc` 
- **PASS** `hard_g98_quota_cpu_and_high_request` 

### Worker 8 — sandbox `aa2524e9-004e-46d6-aed8-82df3ef01946` (pass 10/10)
- Faults: `mid_g09_cpu_request_unschedulable`, `mid_g19_init_hang`, `mid_g29_node_selector_zone`, `mid_g39_sidecar_bad_image`, `mid_g49_termination_grace_zero_probe`, `hard_g59_pvc_missing_storageclass`, `hard_g69_taint_like_node_selector_combo`, `hard_g79_topology_spread_impossible`, `hard_g89_pvc_pending_and_probe`, `hard_g99_label_and_netpol_mismatch`
- **PASS** `mid_g09_cpu_request_unschedulable` 
- **PASS** `mid_g19_init_hang` 
- **PASS** `mid_g29_node_selector_zone` 
- **PASS** `mid_g39_sidecar_bad_image` 
- **PASS** `mid_g49_termination_grace_zero_probe` 
- **PASS** `hard_g59_pvc_missing_storageclass` 
- **PASS** `hard_g69_taint_like_node_selector_combo` 
- **PASS** `hard_g79_topology_spread_impossible` 
- **PASS** `hard_g89_pvc_pending_and_probe` 
- **PASS** `hard_g99_label_and_netpol_mismatch` 

### Worker 9 — sandbox `79581420-d0ae-4571-93d4-c69751249fd3` (pass 10/10)
- Faults: `mid_g10_memory_request_unschedulable`, `mid_g20_init_bad_image`, `mid_g30_priority_class_missing`, `mid_g40_label_app_changed`, `mid_g50_resource_limit_below_request`, `hard_g60_init_and_bad_probe`, `hard_g70_limitrange_min_memory`, `hard_g80_cm_binary_corrupt_nginx`, `hard_g90_automount_false_and_bad_cmd`, `hard_g100_cascading_image_probe_svc`
- **PASS** `mid_g10_memory_request_unschedulable` 
- **PASS** `mid_g20_init_bad_image` 
- **PASS** `mid_g30_priority_class_missing` 
- **PASS** `mid_g40_label_app_changed` 
- **PASS** `mid_g50_resource_limit_below_request` 
- **PASS** `hard_g60_init_and_bad_probe` 
- **PASS** `hard_g70_limitrange_min_memory` 
- **PASS** `hard_g80_cm_binary_corrupt_nginx` 
- **PASS** `hard_g90_automount_false_and_bad_cmd` 
- **PASS** `hard_g100_cascading_image_probe_svc` 

