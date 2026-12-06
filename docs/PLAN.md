# Project Plan: KubeHeal (Project 29, Group MCA-G16)

**KubeHeal: Demonstrating Kubernetes Self-Healing with ReplicaSets, Health Probes and Ansible-Provisioned Monitoring**

## 1. Goal in one sentence

Build a small containerised FastAPI service, deploy it to Kubernetes with a ReplicaSet (3 replicas) and
liveness and readiness probes, provision the cluster, monitoring and CI with Ansible, ship it through
Jenkins + GitHub Actions, and **prove the self-healing live and with numbers**: kill a pod, then show that
Kubernetes notices and replaces it while traffic keeps flowing.

## 2. Scope

**In scope**

- FastAPI service with liveness, readiness, metrics and chaos endpoints
- Multi-stage Docker image pushed to Docker Hub (`sl1ngsh0t/kubeheal`)
- Kubernetes: namespace, Deployment (→ ReplicaSet, 3 replicas), Service, probes, resource limits, and a
  standalone ReplicaSet manifest
- Ansible: minikube, Prometheus + Grafana, the Jenkins container, app deployment, and an automated chaos test that
  asserts recovery
- GitHub Actions: lint + test on push and PR
- Jenkins: lint → test → Docker build → push → deploy → smoke test, triggered by Poll SCM
- Four failure demos, each with a measured recovery time (see §4)
- PDF report with screenshots, plus a reflective note
- **Live** demo on the project owner's laptop

**Out of scope:** Stage 1 and 2 deliverables, image vulnerability scanning, demo video, multi-node and cloud
clusters, service mesh, databases, and autoscaling (stretch goal only).

## 3. Architecture at a glance

```
 GitHub (public) ──push──▶ GitHub Actions: lint + test
        │
        └──poll every 2 min──▶ Jenkins (container, :8090)
                                 │ lint/test → docker build → push ──▶ Docker Hub sl1ngsh0t/kubeheal
                                 └ kubectl set image ────────────────────────────┐
                                                                                 ▼
 Ansible (localhost) ──provisions──▶ minikube ┌─ ns: kubeheal ───────────────────────────┐
     └─ also starts Jenkins                    │ Deployment → ReplicaSet (3) → Pods       │
                                               │   liveness /healthz  readiness /readyz   │
                                               │ Service (NodePort 30080)                 │
                                               └──────────────────────────────────────────┘
                                               ┌─ ns: monitoring ─────────────────────────┐
                                               │ Prometheus + kube-state-metrics + Grafana│
                                               └──────────────────────────────────────────┘
```

Detailed diagrams are in `docs/ARCHITECTURE.md`.

## 4. The demonstrations (the heart of the project)

| # | Failure injected | What Kubernetes does | Mechanism | Target recovery |
|---|------------------|----------------------|-----------|-----------------|
| D1 | `kubectl delete pod <x>` (the brief's main demo) | ReplicaSet sees 2/3 and creates a new pod | ReplicaSet controller reconciliation loop | New pod Ready in < 15 s |
| D2 | `POST /chaos/crash` (process dies) | Container restarts in the same pod, and `RESTARTS` goes up by 1 | `restartPolicy: Always` (kubelet) | < 10 s |
| D3 | `POST /chaos/unhealthy` (app is alive but broken) | Liveness fails 3× and the kubelet kills and restarts the container | Liveness probe | ~15–20 s |
| D4 | `POST /chaos/not-ready` (temporarily overloaded) | Pod leaves the Service endpoints with **no restart**, and traffic goes to the other two | Readiness probe | Instant traffic shift |
| D5 (bonus) | Delete **all** pods | Back to 3/3 | Desired-state reconciliation | < 30 s |

For every demo, `scripts/load-test.sh` runs in parallel and reports **requests sent vs. failed**. The target
for D1, D3 and D4 is 0 failed requests with 3 replicas. That number is the "proof" slide.

## 5. Team split (by area)

| Member | Owns | Phases |
|--------|------|--------|
| **M1**: App & Container | FastAPI app, tests, Dockerfile, docker-compose, chaos endpoints | P1, helps P5 |
| **M2**: Platform | k8s manifests, probe tuning, Ansible roles, Prometheus/Grafana, chaos test role | P2, P3 |
| **M3**: Pipeline & Delivery | GitHub Actions, Jenkins image + Jenkinsfile, PDF report, demo run sheet | P4, P6 |
| All | Setup, chaos measurements, dry runs | P0, P5, P7 |

## 6. Timeline (today is 3 Dec; the deadline is 15 Dec)

| Phase | Dates | Owner | Work | Done when |
|-------|-------|-------|------|-----------|
| P0 Setup | 3 Dec | All | Repo, GitHub remote, Docker Hub repo, install Ansible + Helm | `git push` and `docker login` work |
| P1 App + Docker | 4 Dec | M1 | FastAPI app, tests, Dockerfile, compose | `pytest` green, image < 80 MB, `/healthz` 200 in a container |
| P2 Kubernetes | 5 Dec | M2 | Manifests and tuned probes. Run D1–D4 by hand | All four demos work with `kubectl` alone |
| P3 Ansible + Monitoring | 6–7 Dec | M2 | Roles: cluster, monitoring, jenkins, app, chaos_test. Grafana dashboard | `ansible-playbook site.yml` on a fresh minikube gives a working stack |
| P4 CI/CD | 6–9 Dec | M3 | GitHub Actions first (needs only P1), then Jenkins image, Jenkinsfile, credentials, Poll SCM | A push to `main` reaches a new pod with a new SHA tag with no manual step |
| P5 Chaos + Metrics | 10 Dec | All | Scripts, recovery-time measurement, load test, results table | Numbers recorded (3 runs per scenario, median) |
| P6 Report | 11–12 Dec | M3 (+ all) | PDF report, screenshots, reflective note, README | Every item in `REQUIREMENTS.md` ticked |
| P7 Rehearsal | 13–14 Dec | All | Full rebuild from scratch, two timed live run-throughs, viva prep | Demo under 10 min with no surprises |
| Submit | **15 Dec** | | | |

## 7. Task checklist

### P0 Setup (all)
- [x] Create the `kubeheal` folder, `git init`, first commit with the scaffold
- [x] Create a public GitHub repo `kubeheal` on the owner's account, add teammates as collaborators, push
- [ ] Create a Docker Hub repo `sl1ngsh0t/kubeheal` and an access token for CI
- [x] `pipx install ansible-core` + `pipx inject ansible-core kubernetes docker`
- [x] Install Helm
- [x] `minikube start --driver=docker --memory=4096 --cpus=4` works

### P1 App + Docker (M1)
- [x] `app/main.py` with every endpoint in the CLAUDE.md contract
- [x] `app/tests/test_main.py` (FastAPI `TestClient`): probes, startup delay, chaos gating, metrics
- [x] Multi-stage `Dockerfile` (python:3.12-slim, non-root, exec-form `CMD`, `HEALTHCHECK`)
- [x] `docker-compose.yml` for local runs
- [x] Image size and startup time recorded (SPEC NFR-1, NFR-2)

### P2 Kubernetes (M2)
- [x] `k8s/namespace.yaml`, `deployment.yaml` (3 replicas, probes, limits, Downward API `POD_NAME`)
- [x] `k8s/service.yaml` (NodePort 30080)
- [x] `k8s/replicaset.yaml`: bare ReplicaSet for explaining the concept
- [ ] D1–D4 performed by hand (**done 3 Dec, see RESULTS.md**; screenshots still to take), with screenshots of `kubectl get pods -w`, `kubectl describe pod` (probe events),
      and `kubectl get rs`

### P3 Ansible + Monitoring (M2)
- [x] `ansible/` skeleton: `ansible.cfg`, `inventory.ini`, `requirements.yml`, `group_vars/all.yml`
- [x] Role `cluster`: start minikube, enable metrics-server, create namespaces
- [x] Role `monitoring`: Helm install kube-prometheus-stack with `monitoring/values.yaml` (verified 6 Dec on a fresh minikube; fixes in TROUBLESHOOTING #6, #7)
- [x] Role `jenkins`: build `jenkins/Dockerfile`, run the container on :8090 with the needed mounts
- [x] Role `app`: apply the k8s manifests, wait for rollout
- [x] Role `chaos_test` (tag `chaos`): delete a pod, **assert** that ready replicas return to 3 within N seconds
- [x] `ServiceMonitor` for the app's `/metrics`
- [x] Grafana dashboard: ready pods, restarts, pod age, request rate, 5xx rate (all 10 panels return data via Grafana's query API, 6 Dec; screenshot still to take)

### P4 CI/CD (M3)
- [x] `.github/workflows/ci.yml`: ruff, hadolint, pytest on push and PR
- [x] `jenkins/Dockerfile` (jenkins/jenkins:lts + docker-cli + kubectl)
- [ ] Jenkins credential `dockerhub-creds` (defined by JCasC from `.env`; **needs the owner's Docker Hub token**, until then the pipeline runs in local mode)
- [x] `Jenkinsfile`: Checkout → Lint → Test → Build → Push → Deploy (`kubectl set image` + `rollout status`) →
      Smoke test
- [x] Pipeline job with Poll SCM `H/2 * * * *` (created by JCasC; build #1 on 6 Dec was started by an SCM change)
- [ ] Screenshots: GitHub Actions green check, Jenkins Stage View, Docker Hub tags

### P5 Chaos + Metrics (all)
- [x] `scripts/load-test.sh`: curl loop that counts total and failed requests and which pod answered
- [x] `scripts/chaos-kill-pod.sh`: deletes a random pod, measures time until 3/3 Ready again (also `crash`, `unhealthy`, `not-ready`, `all` for D2–D5)
- [x] `scripts/demo.sh`: guided live demo (pauses between steps)
- [x] Results table: scenario × recovery time × failed requests (3 runs each, median)

### P6 Report (M3, with input from all)
- [ ] PDF report: introduction, problem spec, architecture, implementation (configs and commands), demo
      results, troubleshooting, conclusion, individual contributions
- [ ] Reflective note (≤ 1 page)
- [ ] README with reproducible steps and the Docker Hub link

### P7 Rehearsal (all)
- [ ] `minikube delete` → `ansible-playbook site.yml` → full demo works from scratch
- [ ] Two timed live run-throughs using `docs/DEMO_SCRIPT.md`

## 8. Risks and mitigations

| Risk | Mitigation |
|------|------------|
| Laptop RAM (≈ 2.7 GB free) | Trimmed monitoring values, minikube 4 GB, close browsers and IDEs during the demo |
| Jenkins cannot reach minikube | Host network plus identical mount paths. Fallback: run the deploy stage with `kubectl` from the host |
| Poll SCM is slow (up to 2 min) during the live demo | Push early in the demo, or click "Build Now" |
| No internet or Docker Hub down on demo day | Pre-load the image with `minikube image load`. Screenshots of the CI runs are ready to show |
| Demo looks "too fast to see" | `kubectl get pods -w` in a split terminal, plus a Grafana panel with a 5 s refresh |

## 9. Stretch goals (only if P0–P6 are done)

- HorizontalPodAutoscaler + load spike demo
- PodDisruptionBudget, with `kubectl drain` explained
- Grafana alert rule for "pod restarting too often" firing during D3
