# Handoff: picking up KubeHeal on another laptop

Read `CLAUDE.md` first (stack decisions and gotchas), then `docs/PLAN.md` (checklist). This page is the short
version: how to get running, what is done, and what is next.

## 1. Set up a fresh laptop (Linux)

```bash
git clone https://github.com/SlingggShottt/kubeheal.git && cd kubeheal

# Python 3.12 dev environment (uv: https://docs.astral.sh/uv/; or python3.12 -m venv .venv)
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r app/requirements-dev.txt
cd app && ../.venv/bin/pytest -q && ../.venv/bin/ruff check . && cd ..

# Tools: Docker, minikube, kubectl, Helm (v3 or v4), Ansible with the k8s/docker Python libs
uv tool install ansible-core --with kubernetes --with docker --with-executables-from ansible-core
#   (or: pipx install ansible-core && pipx inject ansible-core kubernetes docker)
ansible-galaxy collection install -r ansible/requirements.yml

# Whole environment: minikube + Prometheus/Grafana + the app (image built locally, no registry needed)
ansible-playbook ansible/site.yml
ansible-playbook ansible/site.yml --tags chaos       # automated self-healing test, should print PASS
```

The playbook prints the Grafana URL and admin password at the end of the monitoring role.
App: `http://$(minikube ip):30080/` · Grafana: `:30300` · Prometheus: `:30900`.

Needs about 4 GB RAM free for minikube, and a few GB of free disk: minikube refuses to start when Docker's disk
is nearly full (see TROUBLESHOOTING #4).

## 2. What is done (all pushed, CI green)

| Phase | Status | Where |
|-------|--------|-------|
| P1 App + Docker | Done | `app/`, `Dockerfile`, `docker-compose.yml`. 24 tests. Image ≈ 46 MB |
| P2 Kubernetes | Done (screenshots still to take) | `k8s/`. D1–D4 measured by hand, see `docs/RESULTS.md` |
| P3 Ansible + monitoring | Done except the **jenkins** role. Monitoring verified end to end on 6 Dec (targets UP, all dashboard panels have data) | `ansible/`, `monitoring/`. Chaos test: ~12 s recovery, 0 failed requests |
| P4 CI/CD | GitHub Actions done. **Jenkins not started** | `.github/workflows/ci.yml` |
| P5 Chaos scripts | Not started | `scripts/` only has `gen-dashboard.py` |
| P6 Report, P7 rehearsal | Not started | |

Problems already hit and fixed (they belong in the report): `docs/TROUBLESHOOTING.md` #1–#7.
Measured numbers for the report: `docs/RESULTS.md`.

## 3. What is next, in order

1. **Docker Hub (project owner):** create the repo `sl1ngsh0t/kubeheal` and an access token for Jenkins.
   Until then, `app_image_source=local` (the default) builds and loads the image straight into minikube.
2. **P4 Jenkins:**
   - `jenkins/Dockerfile`: `jenkins/jenkins:lts` + docker CLI + kubectl (+ python3 for lint/test, or run them in
     a `python:3.12-slim` container from the pipeline).
   - `Jenkinsfile`: Checkout → Lint (ruff, hadolint) → Test (pytest) → Build (`:<short sha>` + `:latest`) → Push
     (credential `dockerhub-creds`) → Deploy (`kubectl -n kubeheal set image deploy/kubeheal
     kubeheal=docker.io/sl1ngsh0t/kubeheal:<sha>` + `rollout status`) → Smoke test (`curl :30080/` and check
     `version == <sha>`).
   - Ansible role `jenkins` (add it to `site.yml` between `monitoring` and `app`): build that image and run it
     with `--network host`, port **8090**, and mounts of `~/.kube`, `~/.minikube` (same absolute paths) and
     `/var/run/docker.sock` (match the docker group GID). See the CLAUDE.md gotchas.
   - Poll SCM `H/2 * * * *`.
3. **P5 scripts:** `scripts/load-test.sh`, `scripts/chaos-kill-pod.sh`, `scripts/demo.sh`. The logic already
   exists in `ansible/roles/chaos_test/tasks/main.yml` (curl loop + delete pod + wait for Ready). Then fill the
   D1–D5 table in `docs/RESULTS.md` (3 runs each, median).
4. **Screenshots** into `docs/screenshots/NN-name.png` as you go (pods -w during D1, describe pod probe events,
   Grafana dashboard, GitHub Actions run, Jenkins stage view, Docker Hub tags).
5. **P6 report + P7 rehearsal** per `docs/PLAN.md`.

## 4. Things that will bite you

- **Image tags:** `k8s/kustomization.yaml` pins a bootstrap tag. The Ansible `app` role overrides it (local mode:
  the current git short SHA; registry mode: whatever is live, so it never rolls back a Jenkins deploy).
  Plain `kubectl apply -k k8s/` uses the pinned tag, which must exist in minikube or on Docker Hub.
- **Don't add Uvicorn workers or Gunicorn:** the crash demo and the chaos flags rely on one process (CLAUDE.md).
- **Readiness also fails while "unhealthy"** on purpose (TROUBLESHOOTING #3). Don't "fix" it back.
- **Keep `.pyc` files in the image** (TROUBLESHOOTING #2). Deleting `__pycache__` doubles pod startup time.
- **Ansible runs from the repo root** (`ansible.cfg` lives there).
