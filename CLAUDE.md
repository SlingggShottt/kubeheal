# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Project

**KubeHeal: Demonstrating Kubernetes Self-Healing with ReplicaSets, Health Probes and Ansible-Provisioned Monitoring**

- Course: DevOps PBL (Experiential Learning), MCA, Section A, faculty: Dr. Deepika K
- Registered project: **#29 — Self-Healing Kubernetes Application**, Group ID **MCA-G16**, team of 3
- Goal: show, live and with numbers, that Kubernetes detects a failed pod or container and replaces it automatically.
  The headline demo is **Kill Pod → Kubernetes detects failure → new Pod automatically created**, while a load
  generator shows that users see little or no downtime.
- Deliverable: **Stage 3, due 15 Dec 2026**. That means the implementation, a **live** demo (no video), and a
  **PDF** report. Stages 1 and 2 are out of scope. The checklist is in `docs/REQUIREMENTS.md`.

## Mandated tech (from the project brief: do not swap these out)

| Area | Requirement | How we meet it |
|------|-------------|----------------|
| Docker | Containerised application | FastAPI app → multi-stage `Dockerfile` → Docker Hub |
| Kubernetes | ReplicaSet, liveness/readiness probes | `Deployment` (owns a ReplicaSet) with **3 replicas**, plus a standalone `k8s/replicaset.yaml` for explaining the concept |
| Ansible | Deploy monitoring/test environment | `ansible/site.yml` brings up minikube, Prometheus + Grafana, Jenkins, the app, and an automated chaos test |
| CI/CD | Jenkins job or equivalent | **Jenkins** (build → push → deploy) **+ GitHub Actions** (lint + test on every push and PR) |

## Stack decisions (agreed with the team: do not change without asking)

- **App:** Python 3.12, **FastAPI**, served by **Uvicorn with a single process per pod**. Replicas scale it, not
  workers. That keeps the PID-1 and crash semantics simple.
- **Cluster:** minikube (docker driver, single node) on the project owner's laptop. This laptop runs the live demo.
- **Registry:** Docker Hub, **`docker.io/sl1ngsh0t/kubeheal`**. Tags: `:<git-short-sha>` and `:latest`.
  Deploy by SHA, never by `latest` alone.
- **Source:** **public** GitHub repo on the project owner's personal account. Jenkins needs no GitHub token.
- **CI split:**
  - *GitHub Actions* (`.github/workflows/ci.yml`): ruff, hadolint and pytest on push and PR. It has no
    registry or cluster access.
  - *Jenkins* (`Jenkinsfile`): Checkout → Lint → Test → Docker build → Push → Deploy (`kubectl set image` +
    `rollout status`) → Smoke test.
  - **No Trivy or image scanning.** The team chose lint and tests only.
- **Jenkins trigger:** **Poll SCM** (`H/2 * * * *`), because GitHub webhooks cannot reach localhost. During
  the live demo, use "Build Now" if waiting up to 2 minutes is awkward.
- **Jenkins hosting:** a container from `jenkins/Dockerfile` (jenkins/jenkins:lts + docker-cli + kubectl), started
  by Ansible on port **8090**.
- **Monitoring:** `kube-prometheus-stack` Helm chart with trimmed values (`monitoring/values.yaml`). It provides
  Prometheus, Grafana and kube-state-metrics. Alertmanager and node-exporter are disabled to save RAM.
- **Ansible:** runs against `localhost` with the `kubernetes.core` (`k8s`, `helm`) and `community.docker`
  collections.

## Repository layout (target: create files as phases progress)

```
app/                    FastAPI service: main.py, requirements*.txt, tests/
Dockerfile              multi-stage, non-root, HEALTHCHECK
docker-compose.yml      local dev run only
Jenkinsfile             lint → test → build → push → deploy → smoke test
.github/workflows/      ci.yml: lint + test
jenkins/                Dockerfile for the Jenkins controller (docker-cli + kubectl)
k8s/                    namespace, deployment, service, replicaset (concept demo), servicemonitor
ansible/                site.yml + roles: cluster, monitoring, jenkins, app, chaos_test
monitoring/             Helm values + Grafana dashboard JSON
scripts/                chaos-kill-pod.sh, load-test.sh, demo.sh
docs/                   PLAN, SPEC, ARCHITECTURE, DEMO_SCRIPT, TROUBLESHOOTING, report/, screenshots/
```

## App contract (keep endpoints stable: the probes, tests, and demo scripts depend on them)

| Endpoint | Purpose |
|----------|---------|
| `GET /` | JSON `{pod, version, uptime_s}`. The pod name shows which replica answered. |
| `GET /healthz` | **Liveness.** 200 unless the "unhealthy" flag is set, then 500. |
| `GET /readyz` | **Readiness.** 503 until `STARTUP_DELAY_S` has passed, or while the "not-ready" or "unhealthy" flag is set (an unhealthy pod is drained before liveness restarts it). |
| `GET /metrics` | Prometheus metrics (`prometheus-fastapi-instrumentator` or `prometheus_client`). |
| `POST /chaos/crash` | Process exits (`os._exit(1)`), the container dies, and the kubelet restarts it. |
| `POST /chaos/unhealthy` | Liveness starts failing, and the kubelet restarts the container after `failureThreshold`. |
| `POST /chaos/not-ready` | Readiness fails, and the pod leaves the Service endpoints without restarting. |
| `POST /chaos/recover` | Clears the flags. |

- Chaos routes return 404 unless `CHAOS_ENABLED=true`.
- Env vars: `APP_VERSION`, `STARTUP_DELAY_S` (default 5), `CHAOS_ENABLED` (default false), `PORT` (default 8080).
  `POD_NAME` comes from the Downward API.
- FastAPI's auto `/docs` page is fine to leave on. It is handy in the live demo.

## Gotchas (read before you touch the app or the CI)

- **Single process only.** With one Uvicorn process, `os._exit(1)` kills PID 1, so the container really
  restarts, and in-memory chaos flags are safe. If anyone adds `--workers N` or Gunicorn, the crash demo and
  the flags break: the master respawns workers, and each worker has its own memory.
- **Run Uvicorn as PID 1** via exec-form `CMD [...]`, with no shell wrapper, so signals and exits reach Kubernetes.
- **Probe timing drives the demo.** Liveness `periodSeconds: 5`, `failureThreshold: 3` gives a restart in about 15 s.
  Readiness `periodSeconds: 3`. Tune them in one place, `k8s/deployment.yaml`.
- **Liveness ≠ readiness.** Liveness must never check downstream dependencies, or it causes restart storms.
- **Jenkins → minikube access.** Run the Jenkins container with `--network host` and mount `~/.kube` and
  `~/.minikube` at the **same absolute paths**, because the kubeconfig uses absolute cert paths. Mount
  `/var/run/docker.sock` so Jenkins can build images, and match the docker group GID.
- **Port clash.** The app uses 8080 and Jenkins defaults to 8080 too, so **Jenkins runs on 8090**.
- **RAM is tight.** The laptop has 14 GB and is usually ~11 GB used. Start minikube with `--memory=4096 --cpus=4`,
  use the trimmed monitoring values, and close other heavy apps before the live demo.
- **Grafana memory.** Grafana 13 needs a 512 Mi limit and its sidecars 192 Mi. Lower values get OOMKilled
  (TROUBLESHOOTING #7).
- **Paths with spaces.** `kubernetes.core.helm` does not quote `values_files`, so Helm values are passed inline
  (TROUBLESHOOTING #6). Keep it that way.
- **Disk.** Keep ≥ 3 GB free on `/`. The Jenkins image is 1.2 GB, and minikube stops near 99% (#4, #8).
- **Offline fallback.** If Docker Hub is unreachable on demo day, `minikube image load sl1ngsh0t/kubeheal:<sha>`
  works because the pull policy is `IfNotPresent`.

## Commands (targets: keep this section accurate as files land)

```bash
# app
cd app && pip install -r requirements-dev.txt && pytest -q && ruff check .
docker build -t kubeheal:dev . && docker run -p 8080:8080 -e CHAOS_ENABLED=true kubeheal:dev

# whole environment via Ansible
ansible-galaxy collection install -r ansible/requirements.yml
ansible-playbook ansible/site.yml                  # cluster, monitoring, jenkins, app
ansible-playbook ansible/site.yml --tags chaos     # automated self-heal test
# Jenkins: http://localhost:8090, user admin, password in .secrets/jenkins-admin-password (gitignored)

# manual self-healing demo
kubectl -n kubeheal get pods -w
./scripts/chaos-kill-pod.sh                         # deletes a random app pod, prints recovery time
./scripts/load-test.sh                              # continuous requests, counts non-200s
./scripts/chaos-kill-pod.sh crash|unhealthy|not-ready|all   # D2-D5, add --csv FILE to record results
./scripts/demo.sh                                   # guided live demo (--auto for an unattended rehearsal)
```

## Team ownership (split by area)

| Member | Area |
|--------|------|
| Member 1 | App (FastAPI), Dockerfile, unit tests, docker-compose |
| Member 2 | Kubernetes manifests, Ansible roles, Prometheus/Grafana |
| Member 3 | Jenkins + GitHub Actions pipelines, PDF report, live-demo run sheet |

The names are still placeholders. Fill them in `README.md` when the team provides them.

## Working conventions

- Small, reviewable commits with conventional prefixes (`feat:`, `fix:`, `docs:`, `ci:`, `k8s:`, `ansible:`).
- Every manifest carries `app.kubernetes.io/name: kubeheal` labels and resource requests and limits.
- Container runs as non-root, read-only root filesystem, with `/tmp` as an emptyDir.
- Any problem we hit and fix goes in `docs/TROUBLESHOOTING.md` (problem → cause → fix), because the report
  needs it.
- Save screenshots to `docs/screenshots/NN-short-name.png` as you go, not at the end. They go in the PDF report.
- No secrets in git: Docker Hub credentials live in a Jenkins credential (`dockerhub-creds`) and locally in `.env`
  (which is gitignored).

## Status

Track progress in `docs/PLAN.md` (checkbox list). Update it when a task is finished.
