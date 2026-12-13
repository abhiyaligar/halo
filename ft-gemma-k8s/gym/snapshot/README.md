# Daytona snapshot and worker runtime

Build the Daytona snapshot through the [Gym dashboard](../README.md#run-all-40-cases-from-the-dashboard)
or the [snapshot CLI recipe](../CLI_REFERENCE.md#common-recipes). The build helper is
`build_snapshot.py`. Its image build context is the parent `gym/` directory. See
the [Dockerfile](../Dockerfile) for the files copied into the image.

| Runtime file | Role |
|---|---|
| `start_k8s.sh` | Starts k3s and waits for node readiness |
| `suite_runner.py` | Runs the assigned cases and writes progress and results |
| `fault_generator.py` | Loads and injects the selected scenario |
| `sandbox_agent.py` | Calls the model, executes tool actions, and verifies repairs |
| `manifest_action.py` | Validates structured manifest actions |

The host syncs the current runtime scripts and assigned fault modules into each new worker
before the suite begins. The worker reuses those files for all its assigned cases.
