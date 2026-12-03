# Troubleshooting Log

The Stage 3 report must describe "any troubleshooting performed". Log every non-trivial problem here **as it
happens**.

| # | Date | Phase | Problem (symptom / error) | Root cause | Fix | Ref (commit / screenshot) |
|---|------|-------|---------------------------|------------|-----|---------------------------|
| 1 | 3 Dec | P1 | First `docker build` sat on the `pip install` step for ~86 min, then failed with exit code 1 | Transient network stall from the build container to PyPI (a `pip download` from a fresh container worked straight after, and the retry built in ~20 s). pip's default behaviour retries for a long time | Retried the build. Added `PIP_DEFAULT_TIMEOUT=30` to the builder stage so a stall fails fast, and wrapped manual builds in `timeout` | `Dockerfile` (builder stage) |
| 2 | 3 Dec | P2 | D1: replacement pod took 16 s to become Ready, although `STARTUP_DELAY_S=5`. Logs showed 10 s between container start and "Uvicorn running", and the pod cgroup reported ~6 s of CPU throttling | The Dockerfile deleted the venv's `__pycache__` to save space. With a read-only rootfs Python cannot write new `.pyc` files, so **every** pod start recompiled FastAPI/Pydantic from source, inside a 250m CPU limit | Keep pip's precompiled bytecode and `compileall` the app code at build time. Startup at 0.25 CPU fell from ~13 s to ~7.5 s (3 runs each, laptop under load). Image +2 MB | `Dockerfile` |
| 3 | 3 Dec | P2 | D3 (`/chaos/unhealthy`): 7 of 435 requests failed while the kubelet restarted the container | `/readyz` still returned 200 while `/healthz` returned 500, so the pod stayed in the Service until the moment it was killed. Liveness restarts containers but never drains traffic | `/readyz` now also returns 503 while unhealthy. Readiness (every 3 s) removes the pod from the Service ~12 s before liveness restarts it. Re-run: 0 / 456 and 0 / 503 failed | `app/main.py`, `k8s/deployment.yaml` |
