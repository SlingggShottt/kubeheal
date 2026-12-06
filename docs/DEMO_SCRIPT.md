# Live Demo Script (target 7–8 minutes)

## Pre-flight (do this before the evaluator arrives)

- [ ] `minikube status` shows Running, and `kubectl -n kubeheal get pods` shows 3/3 Ready
- [ ] Grafana open at `http://$(minikube ip):30300` (NodePort, no port-forward to drop), "KubeHeal: self-healing" dashboard on a 5 s refresh
- [ ] Jenkins on :8090 with the last build green
- [ ] Terminal split into 3 panes:
  - **A**: `kubectl -n kubeheal get pods -o wide -w`
  - **B**: `./scripts/load-test.sh`
  - **C**: `./scripts/demo.sh`: walks through every step below, pausing for Enter (rehearse with `--auto`)
- [ ] Font size raised, notifications off, image pre-loaded with `minikube image load`, CI screenshots ready as a fallback

## Flow

| # | Time | Show | Say |
|---|------|------|-----|
| 1 | 0:00 | Architecture diagram | "Three replicas behind a Service. The kubelet and the ReplicaSet controller watch them." |
| 2 | 0:45 | Change `/` message → commit → push → GitHub Actions ✔ → Jenkins "Build Now" → stages turn green | "CI/CD: GitHub Actions lints and tests every push. Jenkins builds, pushes to Docker Hub, and deploys the new SHA tag with no downtime." |
| 3 | 2:00 | `kubectl get deploy,rs,pods -n kubeheal` | "The Deployment owns a ReplicaSet whose job is to keep exactly 3 pods." |
| 4 | 2:30 | **D1:** `./scripts/chaos-kill-pod.sh` | "I delete a pod. Watch pane A: Terminating, then a new pod is ContainerCreating and Running. Pane B shows zero failed requests." |
| 5 | 3:45 | **D3:** `./scripts/chaos-kill-pod.sh unhealthy` + `kubectl describe pod` | "The app is alive but sick. Liveness fails 3 times, the kubelet restarts the container, and RESTARTS goes up by 1." |
| 6 | 5:00 | **D4:** `./scripts/chaos-kill-pod.sh not-ready` + `kubectl get endpointslices` | "Readiness only removes the pod from traffic. There is no restart, and the other pods absorb the load." |
| 7 | 6:00 | Grafana dashboard | "The dip and the recovery, as measured by Prometheus." |
| 8 | 6:45 | Results table | "Pod killed: new pod Ready in a median 12.8 s with 0 failed requests over 3 runs. A hung process is drained first, so 0 failed there too." |
| 9 | 7:15 | `ansible-playbook site.yml --tags chaos` | "The same test, automated, asserts recovery. This is how you would gate it in CI." |

## Likely viva questions

- Deployment vs. ReplicaSet vs. Pod: who owns whom, and why we don't create bare pods
- Liveness vs. readiness vs. startup probe, and what goes wrong if liveness checks the database
- What `CrashLoopBackOff` is, and why the backoff is exponential
- Why the pod name changes in D1 but not in D3
- What happens with `replicas: 1` (downtime during recovery, so why 3)
- How Ansible differs from `kubectl apply` (idempotent, whole-environment provisioning, including Helm and the cluster itself)
