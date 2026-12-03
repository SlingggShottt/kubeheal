# Troubleshooting Log

The Stage 3 report must describe "any troubleshooting performed". Log every non-trivial problem here **as it
happens**.

| # | Date | Phase | Problem (symptom / error) | Root cause | Fix | Ref (commit / screenshot) |
|---|------|-------|---------------------------|------------|-----|---------------------------|
| 1 | 3 Dec | P1 | First `docker build` sat on the `pip install` step for ~86 min, then failed with exit code 1 | Transient network stall from the build container to PyPI (a `pip download` from a fresh container worked straight after, and the retry built in ~20 s). pip's default behaviour retries for a long time | Retried the build. Added `PIP_DEFAULT_TIMEOUT=30` to the builder stage so a stall fails fast, and wrapped manual builds in `timeout` | `Dockerfile` (builder stage) |
