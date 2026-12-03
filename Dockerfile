# KubeHeal image: multi-stage, non-root, single Uvicorn process as PID 1.
#   docker build --build-arg APP_VERSION=$(git rev-parse --short HEAD) -t kubeheal:dev .

ARG PYTHON_VERSION=3.12

# ---- builder: install dependencies into a self-contained virtualenv --------
FROM python:${PYTHON_VERSION}-slim AS builder

# PIP_DEFAULT_TIMEOUT: fail fast on a network stall instead of hanging (see TROUBLESHOOTING #1).
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=30

RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH

COPY app/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
 && pip uninstall -y pip

# ---- runtime: only the venv and the app code -------------------------------
FROM python:${PYTHON_VERSION}-slim AS runtime

ARG APP_VERSION=dev
LABEL org.opencontainers.image.title="kubeheal" \
      org.opencontainers.image.description="Demo service for Kubernetes self-healing" \
      org.opencontainers.image.source="https://github.com/SlingggShottt/kubeheal" \
      org.opencontainers.image.revision="${APP_VERSION}"

# PYTHONDONTWRITEBYTECODE: the root filesystem is read-only in Kubernetes.
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_VERSION=${APP_VERSION} \
    PORT=8080

RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

COPY --from=builder /opt/venv /opt/venv
WORKDIR /app
# Code is owned by root and only readable by the app user, so the app cannot modify itself.
COPY app/main.py app/healthcheck.py ./
# The rootfs is read-only at runtime, so Python can never write .pyc files there. Keep pip's
# precompiled bytecode in the venv (see TROUBLESHOOTING #2) and precompile our own code too.
RUN python -m compileall -q /app

USER 10001:10001
EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "healthcheck.py"]

# Exec form, no shell: Python/Uvicorn is PID 1, so signals and exit codes reach the runtime.
CMD ["python", "main.py"]
