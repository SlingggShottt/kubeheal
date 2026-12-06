# KubeHeal

**Demonstrating Kubernetes Self-Healing with ReplicaSets, Health Probes and Ansible-Provisioned Monitoring**

> DevOps PBL · Project 29 · Group MCA-G16

Kill a pod, and Kubernetes notices and brings it back while traffic keeps flowing. This repo contains a small
FastAPI service packaged with Docker, deployed to Kubernetes with a ReplicaSet and liveness and readiness probes,
provisioned (with Prometheus, Grafana and Jenkins) by Ansible, and shipped through Jenkins + GitHub Actions.

- Source: https://github.com/SlingggShottt/kubeheal
- Docker image: [`sl1ngsh0t/kubeheal`](https://hub.docker.com/r/sl1ngsh0t/kubeheal)

## Results at a glance

Measured on a laptop minikube, 3 replicas, ~20 req/s of load throughout (3 runs each, median;
details in [docs/RESULTS.md](docs/RESULTS.md)):

| Failure injected | What Kubernetes does | Recovery | Failed requests |
|------------------|----------------------|----------|-----------------|
| D1 `kubectl delete pod` | ReplicaSet creates a new pod | **12.8 s** to Ready | **0** |
| D2 process crash | kubelet restarts the container | 3.7 s to restart, 16.1 s to Ready | 2–6 |
| D3 app hung (liveness fails) | drained by readiness, restarted by liveness | 17.8 s to restart | **0** |
| D4 not ready | removed from the Service, no restart | 3.5 s out, 4.8 s back | **0** |
| D5 delete all pods | ReplicaSet recreates all 3 | 10.6 s | ~15 (real outage) |

CI/CD: `git push` → Jenkins (Poll SCM) → lint, test, build, deploy → new version serving traffic in **~2 min**,
with no manual step.

## How it fits together

```
 GitHub ──push──▶ GitHub Actions: ruff · hadolint · pytest · image build check
    └──poll 2 min──▶ Jenkins (:8090): lint → test → docker build → push / load → kubectl set image → smoke test
                                                                                  │
 Ansible (site.yml) ──▶ minikube ┌ ns kubeheal: Deployment → ReplicaSet (3) → Pods ┘ ← liveness /healthz
                                 │              Service NodePort 30080                 readiness /readyz
                                 └ ns monitoring: Prometheus · Grafana · kube-state-metrics
```

More diagrams: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Reproduce it

Tested on Linux (Ubuntu) with Docker 29, minikube 1.39, kubectl 1.37, Helm 4, ansible-core 2.21, Python 3.12.
Needs about **4 GB of free RAM** for minikube and **≥ 3 GB of free disk** (minikube refuses to start when Docker's
disk is nearly full).

```bash
git clone https://github.com/SlingggShottt/kubeheal.git && cd kubeheal

# 1. Ansible with the Kubernetes and Docker Python libraries, plus the collections
python3.12 -m venv ~/.local/share/ansible-venv
~/.local/share/ansible-venv/bin/pip install ansible-core kubernetes docker
ln -s ~/.local/share/ansible-venv/bin/ansible* ~/.local/bin/
ansible-galaxy collection install -r ansible/requirements.yml

# 2. Everything: minikube, Prometheus + Grafana, Jenkins, the app (~10 min the first time)
ansible-playbook ansible/site.yml

# 3. Automated self-healing test: kills a pod under load, asserts recovery ≤ 30 s and 0 failed requests
ansible-playbook ansible/site.yml --tags chaos       # prints PASS: replaced in ~12 s with 0 failed requests
```

| What | Where |
|------|-------|
| App | `http://$(minikube ip):30080/` (`/docs` for the API page) |
| Grafana | `http://$(minikube ip):30300`, user `admin`, password printed by the playbook. Dashboard "KubeHeal: self-healing" |
| Prometheus | `http://$(minikube ip):30900` |
| Jenkins | `http://localhost:8090`, user `admin`, password in `.secrets/jenkins-admin-password` |

Re-run one part with tags: `--tags cluster`, `monitoring`, `jenkins`, `app`, `chaos`.

### Docker Hub (optional)

Without credentials, Jenkins and Ansible build the image locally and `minikube image load` it. To push to
Docker Hub, put an access token in `.env` (gitignored) and restart Jenkins:

```bash
printf 'DOCKERHUB_USER=sl1ngsh0t\nDOCKERHUB_TOKEN=dckr_pat_...\n' > .env
ansible-playbook ansible/site.yml --tags jenkins     # pipeline now runs the Push stage
```

## Watch it heal

Three terminals:

```bash
kubectl -n kubeheal get pods -o wide -w              # A: pods come and go
./scripts/load-test.sh                               # B: requests sent / failed, which pod answered
./scripts/chaos-kill-pod.sh                          # C: D1, or: crash | unhealthy | not-ready | all
```

`./scripts/demo.sh` walks through the whole live demo ([docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md)), pausing
before each step.

For local development without Kubernetes: `docker compose up --build`, then open http://localhost:8080/docs.
Unit tests: `cd app && pip install -r requirements-dev.txt && pytest -q && ruff check .`

## Repository layout

| Path | Contents |
|------|----------|
| `app/` | FastAPI service (`main.py`), 24 unit tests |
| `Dockerfile`, `docker-compose.yml` | Multi-stage, non-root, read-only image (~46 MB compressed) |
| `k8s/` | Namespace, Deployment (3 replicas, startup/readiness/liveness probes), Service, concept ReplicaSet, ServiceMonitor |
| `ansible/` | `site.yml` and roles `cluster`, `monitoring`, `jenkins`, `app`, `chaos_test` |
| `monitoring/` | kube-prometheus-stack values, Grafana dashboard (generated by `scripts/gen-dashboard.py`) |
| `jenkins/`, `Jenkinsfile` | Jenkins controller image (configured as code) and the delivery pipeline |
| `.github/workflows/ci.yml` | Lint, tests, Ansible syntax check, image build check on every push and PR |
| `scripts/` | `load-test.sh`, `chaos-kill-pod.sh`, `demo.sh` |
| `docs/` | Plan, spec, architecture, demo script, results, troubleshooting log |

## Documentation

- [**Handoff: start here on a new laptop**](docs/HANDOFF.md)
- [Plan & timeline](docs/PLAN.md)
- [Requirement specification](docs/SPEC.md)
- [Architecture & CI/CD design](docs/ARCHITECTURE.md)
- [Demo script](docs/DEMO_SCRIPT.md)
- [Measured results](docs/RESULTS.md)
- [Troubleshooting log](docs/TROUBLESHOOTING.md)

## Team

| Name | USN | Area |
|------|-----|------|
|  |  | App, Dockerfile, tests |
|  |  | Kubernetes, Ansible, monitoring |
|  |  | Jenkins, GitHub Actions, report |
