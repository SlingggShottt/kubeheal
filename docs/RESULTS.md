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

## Self-healing demos (D1–D5, PLAN §4)

_To be filled in P5: 3 runs per scenario, report the median._

| Demo | Run 1 | Run 2 | Run 3 | Median recovery | Failed requests |
|------|-------|-------|-------|-----------------|-----------------|
| D1 delete pod | | | | | |
| D2 crash | | | | | |
| D3 unhealthy | | | | | |
| D4 not-ready | | | | | |
| D5 delete all | | | | | |
