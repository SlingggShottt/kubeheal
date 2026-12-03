# Requirement Specification: KubeHeal service

*(Problem definition and non-functional requirements; reused in the report.)*

## 1. Problem

Services crash, hang, or get killed (bad deploy, memory leak, node problem, human error). Restarting them by
hand is slow and error-prone. The project shows that a properly configured Kubernetes workload **detects these
failures and recovers by itself** while users keep being served.

## 2. Service description

A small stateless HTTP API ("KubeHeal", built with FastAPI) that reports which pod served the request. It exposes health and
metrics endpoints, plus fault-injection ("chaos") endpoints that trigger each failure mode on demand.

## 3. Inputs

| Input | Type | Example |
|-------|------|---------|
| HTTP `GET /` | request | `curl http://<node-ip>:30080/` |
| HTTP `POST /chaos/{crash,unhealthy,not-ready,recover}` | request (only when `CHAOS_ENABLED=true`) | `curl -X POST …/chaos/crash` |
| `PORT` | env, int | `8080` |
| `APP_VERSION` | env, string | git short SHA, injected at build time |
| `STARTUP_DELAY_S` | env, int | `5`: simulates warm-up so readiness has something to gate |
| `CHAOS_ENABLED` | env, bool | `true` in the demo, `false` by default |
| `POD_NAME` | env (Downward API) | `kubeheal-7c9d8-abcde` |

## 4. Outputs

| Endpoint | Success | Failure |
|----------|---------|---------|
| `GET /` | `200 {"pod": "...", "version": "...", "uptime_s": 12.3}` | n/a |
| `GET /healthz` | `200 {"status":"ok"}` | `500` when the unhealthy flag is set |
| `GET /readyz` | `200 {"ready":true}` | `503` during warm-up, or when the not-ready or unhealthy flag is set |
| `GET /metrics` | Prometheus text format | n/a |
| `POST /chaos/*` | `202 Accepted` | `404` when chaos is disabled |

## 5. Non-functional requirements

| ID | Requirement | Target | How verified |
|----|-------------|--------|--------------|
| NFR-1 | Image size | < 80 MB compressed | `docker images` and the Docker Hub tag page |
| NFR-2 | Startup → Ready | ≤ `STARTUP_DELAY_S` + 3 s | `kubectl get pods -w` timestamps |
| NFR-3 | Recovery after pod deletion | New pod Ready < 15 s | `scripts/chaos-kill-pod.sh` |
| NFR-4 | Recovery after a hang | Restart < 25 s | Liveness timing (5 s × 3) + startup |
| NFR-5 | Availability during a single-pod failure | 0 failed requests with 3 replicas | `scripts/load-test.sh` |
| NFR-6 | Resource footprint per pod | ≤ 100m CPU / 128 Mi request, 250m / 256 Mi limit | Manifest + `kubectl top pods` |
| NFR-7 | Security | Non-root UID, read-only rootfs, chaos off by default, no secrets in git | Manifest review |
| NFR-8 | Maintainability | Lint + unit tests in CI (GitHub Actions + Jenkins), one command to rebuild the whole environment (Ansible) | CI runs, `ansible-playbook site.yml` |
| NFR-9 | Sustainability | Slim base image, small replica count, local cluster (no idle cloud VMs) | Design choice |
| NFR-10 | Reproducibility | A fresh machine reaches the full demo by following the README | P7 dry run |

## 6. Assumptions and constraints

- Single-node minikube on a laptop with about 4 GB given to the cluster
- Stateless app, so any pod can serve any request and replacing a pod loses no data
- Internet access for Docker Hub pulls (with an offline fallback via `minikube image load`)
