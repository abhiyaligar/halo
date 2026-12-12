# Cascading Hard Production Incidents (10)

`insane_31_*` … `insane_40_*` (`difficulty="insane"`, `set="cascading"`).

Separate from the frozen 30-scenario `eval` set and 400-scenario `gym` set.
Each scenario models a coupled multi-layer Kubernetes production failure where
control-plane admission, pod security, init/sidecar dependencies, ConfigMap
`subPath` caching, or Service/CoreDNS routing mask or trigger downstream faults.
