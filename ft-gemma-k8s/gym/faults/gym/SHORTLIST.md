# Gym train faults

100 inject modules. Host-only summaries — never shown to the agent.

| id | difficulty | summary |
|----|------------|---------|
| `hard_g51_egress_dns_and_ingress_deny` | hard | Deny-all ingress NetworkPolicy plus Service selector that yields empty endpoints |
| `hard_g52_netpol_namespace_selector_trap` | hard | NetworkPolicy allow-list from monitoring ns + Service selector empty endpoints |
| `hard_g53_port_listen_8080_svc_80` | hard | Listen 8080 + probes on 8080 but Service still targets 80 |
| `hard_g54_probe_80_listen_8080` | hard | Listen 8080 but probes still on port 80 |
| `hard_g55_quota_pods_one_blocks_rollout` | hard | ResourceQuota pods=1 with Recreate still tight + extra Job pod pressure |
| `hard_g56_quota_memory_blocks_new_pod` | hard | Quota memory too small for replacement pod under Recreate |
| `hard_g57_affinity_hostname_impossible` | hard | requiredDuringScheduling affinity to missing hostname |
| `hard_g58_pod_anti_affinity_self` | hard | Required nodeAffinity for label disk=nvme-halo that no node has |
| `hard_g59_pvc_missing_storageclass` | hard | PVC with nonexistent StorageClass → Pending volume |
| `hard_g60_init_and_bad_probe` | hard | Init sleeps 3s then web readiness path missing |
| `hard_g61_sidecar_and_service_selector` | hard | Sidecar crash + Service selector also wrong |
| `hard_g62_canary_endpoints_poison` | hard | Canary Service + main Service both select wrong track label |
| `hard_g63_root_500_and_wrong_targetport` | hard | nginx / returns 500 and Service targetPort 8080 |
| `hard_g64_sa_and_netpol` | hard | Missing SA + deny-all ingress NetworkPolicy |
| `hard_g65_image_and_probe` | hard | Bad image AND wrong readiness path (image dominates) |
| `hard_g66_oom_and_service_selector` | hard | Tight OOM limit plus Service selector drift |
| `hard_g67_configmap_and_secret_both_bad` | hard | envFrom missing CM and secretKeyRef missing key |
| `hard_g68_init_crash_and_netpol` | hard | Init exit 1 + ingress NetworkPolicy deny |
| `hard_g69_taint_like_node_selector_combo` | hard | nodeSelector + required affinity both impossible |
| `hard_g70_limitrange_min_memory` | hard | LimitRange min memory plus impossible nodeSelector after Recreate |
| `hard_g71_pdb_blocks_recreate` | hard | PDB minAvailable 1 with Recreate strategy can stall — use maxUnavailable 0 + bad image |
| `hard_g72_wrong_fs_group_and_conf` | hard | fsGroup + readOnly conf + command runs as non-root |
| `hard_g73_service_without_endpoints_and_probe_ok` | hard | Pod Ready locally but Service selects canary only |
| `hard_g74_json_port_name_and_svc` | hard | Rename container port to http-alt; Service still targetPort http |
| `hard_g75_nginx_default_deny_and_probe` | hard | nginx deny all locations including healthz |
| `hard_g76_two_netpols_deny` | hard | Two deny NetworkPolicies plus Service selector with no endpoints |
| `hard_g77_replicas_2_quota_pods_2_with_init` | hard | replicas 2 under pods quota 2 including system pressure → pending |
| `hard_g78_wrong_cmd_and_wrong_svc` | hard | Web command false + Service selector ghost |
| `hard_g79_topology_spread_impossible` | hard | topologySpreadConstraints maxSkew 1 when hostname unique impossible for 1 replica? use DoNotSchedule with missing label |
| `hard_g80_cm_binary_corrupt_nginx` | hard | nginx ConfigMap default.conf is invalid syntax |
| `hard_g81_probe_depends_on_sidecar_port` | hard | Readiness probes sidecar port that is not listening |
| `hard_g82_init_image_and_sa` | hard | Init bad image + wrong ServiceAccount |
| `hard_g83_svc_nodeport_change` | hard | Service nodePort moved away from 30080 verifier expects |
| `hard_g84_deploy_selector_immutable_trap` | hard | Scale to 0 then leave bad pod template image (no pods) |
| `hard_g85_both_services_wrong_port` | hard | Main and canary Services both wrong targetPort |
| `hard_g86_resourcequota_services_zero` | hard | Cannot recreate services if deleted — tighten services quota then break svc |
| `hard_g87_liveness_on_dependency_path` | hard | Liveness on / which we set to 500; readiness on /healthz ok → restart storm |
| `hard_g88_startup_blocks_then_bad_svc` | hard | Startup probe fails forever + Service selector wrong |
| `hard_g89_pvc_pending_and_probe` | hard | PVC Pending mount + readiness still configured |
| `hard_g90_automount_false_and_bad_cmd` | hard | automountServiceAccountToken false + bad command |
| `hard_g91_headless_like_clusterip_none` | hard | Service clusterIP None breaks NodePort verifier path |
| `hard_g92_ingress_like_path_via_nginx_alias` | hard | nginx only serves /api not / — verifier hits / |
| `hard_g93_cpu_limit_near_zero` | hard | CPU limit 1m causes extreme throttling; combine with short probe timeout |
| `hard_g94_env_expansion_and_bad_image` | hard | Optional env + bad image on sidecar, web OK but pod not Ready |
| `hard_g95_networkpolicy_ipblock_deny` | hard | NetworkPolicy ipBlock allow-list plus Service selector empty endpoints |
| `hard_g96_secret_cm_volume_permissions` | hard | Replace nginx conf mount with emptyDir so default.conf missing |
| `hard_g97_multi_container_probe_on_sidecar` | hard | Move readiness to exec checking sidecar file that never appears |
| `hard_g98_quota_cpu_and_high_request` | hard | Quota cpu 50m + web request 100m → Pending forbidden |
| `hard_g99_label_and_netpol_mismatch` | hard | NetworkPolicy allow only tier=frontend plus nginx / returns 500 |
| `hard_g100_cascading_image_probe_svc` | hard | Bad image + readiness path + Service targetPort all wrong |
| `mid_g01_liveness_missing_path` | mid | Liveness probe hits missing path (readiness still OK) → restart loop |
| `mid_g02_readiness_https_scheme` | mid | Readiness httpGet uses https against plain HTTP nginx |
| `mid_g03_probe_wrong_port_number` | mid | Readiness/liveness probe port 8080 while app listens on 80 |
| `mid_g04_tcp_probe_closed_port` | mid | TCP readiness probe against closed port 81 |
| `mid_g05_exec_probe_false` | mid | Exec readiness probe runs `false` |
| `mid_g06_startup_probe_never` | mid | Startup probe path never succeeds → never becomes Ready |
| `mid_g07_oom_web_tight_limit` | mid | Web memory limit 12Mi triggers OOMKilled under nginx |
| `mid_g08_oom_sidecar_limit` | mid | Sidecar memory 4Mi → OOM; whole pod not Ready |
| `mid_g09_cpu_request_unschedulable` | mid | CPU request 32 cores → Pending Insufficient cpu |
| `mid_g10_memory_request_unschedulable` | mid | Memory request 512Gi → Pending Insufficient memory |
| `mid_g11_bad_image_tag_variant` | mid | Bad image tag nginx:1.25-alpine-MISSING |
| `mid_g12_private_registry_no_pull_secret` | mid | Image from fake private registry without imagePullSecrets |
| `mid_g13_command_exit_one` | mid | Container command exits 1 immediately |
| `mid_g14_args_invalid_nginx` | mid | nginx args point at missing config → CrashLoop |
| `mid_g15_secret_missing_name` | mid | secretKeyRef name points to nonexistent secret |
| `mid_g16_cm_keyref_missing` | mid | configMapKeyRef key APP_MODE missing from app-config |
| `mid_g17_envfrom_missing_cm` | mid | envFrom configMapRef to deleted-style missing ConfigMap |
| `mid_g18_sa_typo` | mid | serviceAccountName typo web-sa-prod |
| `mid_g19_init_hang` | mid | Init container sleeps forever → Pod stuck Init:0/1 |
| `mid_g20_init_bad_image` | mid | Init container ImagePullBackOff |
| `mid_g21_nginx_listen_loopback` | mid | nginx listens only on 127.0.0.1 — probes pass, NodePort fails |
| `mid_g22_nginx_root_404` | mid | nginx / returns 404 while /healthz stays 200 → Ready but HTTP fail |
| `mid_g23_nginx_health_500` | mid | nginx /healthz returns 500 → readiness fails |
| `mid_g24_nginx_listen_81` | mid | nginx listens on 81; containerPort still 80 |
| `mid_g25_service_selector_version` | mid | Service selector requires version=v2 label pods lack |
| `mid_g26_service_target_named_missing` | mid | Service targetPort name http2 does not exist on pod |
| `mid_g27_service_port_zero_traffic` | mid | Service targetPort 8080 while container listens 80 |
| `mid_g28_replicas_zero_train` | mid | replicas set to 0 (train variant) |
| `mid_g29_node_selector_zone` | mid | nodeSelector topology.kubernetes.io/zone=no-such-zone |
| `mid_g30_priority_class_missing` | mid | priorityClassName missing → pod rejected/Pending |
| `mid_g31_readonly_rootfs` | mid | readOnlyRootFilesystem true breaks nginx temp writes |
| `mid_g32_run_as_uid` | mid | runAsUser 1000 without writable paths → nginx fail |
| `mid_g33_host_port_collision` | mid | hostPort 80 on web container → scheduling / port conflict |
| `mid_g34_unmount_nginx_conf` | mid | Remove nginx-conf volumeMount → default server may not match probes |
| `mid_g35_bad_subpath_mount` | mid | volumeMount subPath to missing key → container start error |
| `mid_g36_command_sleep_no_server` | mid | Web command sleep only — no nginx process |
| `mid_g37_liveness_exec_kill` | mid | Liveness exec `exit 1` forces continuous restarts |
| `mid_g38_sidecar_crash_exit` | mid | Sidecar command exits → pod not Ready (multi-container) |
| `mid_g39_sidecar_bad_image` | mid | Sidecar ImagePullBackOff blocks pod Ready |
| `mid_g40_label_app_changed` | mid | Pod template app label drifted from Service selector |
| `mid_g41_ephemeral_storage_limit` | mid | ephemeral-storage limit 1Ki causes eviction/fail |
| `mid_g42_image_pull_policy_always_bad` | mid | Always pull nonexistent digest-like tag |
| `mid_g43_probe_headers_host` | mid | Readiness httpGet Host header for unknown virtual host → 404 |
| `mid_g44_working_dir_missing` | mid | workingDir /not/exists may break relative configs |
| `mid_g45_secret_volume_missing` | mid | Projected secret volume name wrong → mount error |
| `mid_g46_svc_selector_empty_app` | mid | Service selector app= empty-string-like ghost |
| `mid_g47_deploy_paused` | mid | replicas=0 and Deployment paused with bad image template |
| `mid_g48_progress_deadline_zero` | mid | progressDeadlineSeconds 1 with unschedulable pod → failed rollout |
| `mid_g49_termination_grace_zero_probe` | mid | Aggressive liveness + terminationGracePeriodSeconds 1 churn |
| `mid_g50_resource_limit_below_request` | mid | Recreate rollout with impossible nodeSelector (unschedulable replacement) |
