# Measured Results

Numbers for the report. Record each measurement as it is taken, with the date and how it was measured.

## Non-functional requirements (SPEC §5)

| NFR | Target | Measured | Date | How |
|-----|--------|----------|------|-----|
| NFR-1 Image size | < 80 MB compressed | **≈ 46 MB** compressed (203 MB uncompressed), after keeping bytecode (TROUBLESHOOTING #2) | 3 Dec | `docker save kubeheal:dev \| gzip \| wc -c`; `docker images` |
| NFR-2 Startup → Ready | ≤ `STARTUP_DELAY_S` + 3 s = 8 s | **7.2 s** (`docker run` → first 200 on `/readyz`) | 3 Dec | Local Docker, `STARTUP_DELAY_S=5`. Re-measure in minikube with `kubectl get pods -w` |
| NFR-7 Security (container) | Non-root, read-only rootfs | UID 10001, PID 1 = `python main.py`, writes to `/app` fail with "Read-only file system" | 3 Dec | `docker run --read-only --tmpfs /tmp --cap-drop ALL`, then `docker exec … id` |

## Container-level self-healing (before Kubernetes)

| Check | Result | Date |
|-------|--------|------|
| `POST /chaos/crash` in plain `docker run` | 202 returned, then the container exits with code 1 | 3 Dec |
| Same in docker-compose (`restart: always`) | Container back up, `RestartCount=1` | 3 Dec |
| Docker `HEALTHCHECK` | `healthy` after the start period | 3 Dec |

## Manual run in minikube (P2, 3 Dec)

Image `8db2d06`, 3 replicas, load loop of ~20 req/s against the NodePort. Laptop load average ≈ 3–4.

| Demo | What happened | Recovery | Failed requests |
|------|---------------|----------|-----------------|
| D1 delete pod | ReplicaSet created a replacement in 0.1–0.2 s | New pod Ready in **10.6 s** (14.6 s on an earlier run) | **0** / 234 |
| D2 `/chaos/crash` | Same pod, RESTARTS 0 → 1 | Restarted in **3.7 s**, Ready in 16.7 s | 1 / 288 (requests in flight when the process died) |
| D3 `/chaos/unhealthy` | Drained by readiness, then liveness failed 3× (`statuscode: 500`) and the container restarted | Restart at **15.7 s / 18.6 s**, Ready at 26–29 s | **0** / 456, **0** / 503 |
| D4 `/chaos/not-ready` | Removed from EndpointSlice, RESTARTS stayed 0, 2 endpoints left | Out in 5.2 s, back in 2.7 s after `/chaos/recover` | **0** / 254 |
| Concept ReplicaSet | Deleted 1 of 3 bare-RS pods, a replacement appeared within 2 s; Service still routed only to Deployment pods | | |

Before the fixes in TROUBLESHOOTING #2 and #3, D1 took 16 s to Ready and D3 lost 7 / 435 requests.

## Automated chaos test (`ansible-playbook ansible/site.yml --tags chaos`, 3 Dec)

Image `76124cc`. The role deletes a random pod while a curl loop runs, then asserts recovery ≤ 30 s and 0 failed requests.

| Run | Recovery (delete → replacement Ready) | Pod timestamps (created → Ready) | Requests | Failed | Result |
|-----|---------------------------------------|----------------------------------|----------|--------|--------|
| 1 | 12.2 s | 11 s | 236 | 0 | PASS |
| 2 | 12.1 s | | 235 | 0 | PASS |
| 3 | 12.0 s | | 236 | 0 | PASS |
| 4 (6 Dec, second laptop, image `09af54e`, monitoring stack running) | 11.5 s | | 233 | 0 | PASS |

## Monitoring footprint (6 Dec, `kubectl top pod -n monitoring --containers`, idle)

| Component | Memory |
|-----------|--------|
| Grafana / dashboard sidecar / datasource sidecar | 381 Mi / 88 Mi / 78 Mi |
| Prometheus (+ config reloader) | 317 Mi |
| Prometheus operator | 23 Mi |
| kube-state-metrics | 23 Mi |

## Jenkins pipeline (6 Dec, local mode: `minikube image load` instead of Docker Hub push)

| Build | Trigger | Result | Total | Lint | Test | Build | Load | Deploy + smoke |
|-------|---------|--------|-------|------|------|-------|------|----------------|
| #1 (`bcf027c`) | Poll SCM, ~2 min after `git push` | SUCCESS | 155 s | first run, pulls python/hadolint images | | | | served `version` = `bcf027c` |
| #2 (`bcf027c`) | Build Now | SUCCESS | 56 s | 4.1 s | 1.9 s (24 passed) | 41.8 s | 2.2 s | 0.6 s (image already live) |

## Self-healing demos (D1–D5, PLAN §4)

_To be filled in P5: 3 runs per scenario, report the median._

| Demo | Run 1 | Run 2 | Run 3 | Median recovery | Failed requests |
|------|-------|-------|-------|-----------------|-----------------|
| D1 delete pod | | | | | |
| D2 crash | | | | | |
| D3 unhealthy | | | | | |
| D4 not-ready | | | | | |
| D5 delete all | | | | | |
