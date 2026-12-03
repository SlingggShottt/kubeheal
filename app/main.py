"""KubeHeal: a tiny FastAPI service built to demonstrate Kubernetes self-healing.

Endpoints (see CLAUDE.md "App contract"):
  GET  /          which pod answered, app version, uptime
  GET  /healthz   liveness   (500 while the "unhealthy" chaos flag is set)
  GET  /readyz    readiness  (503 during warm-up or while the "not-ready" flag is set)
  GET  /metrics   Prometheus metrics
  POST /chaos/*   fault injection, only registered when CHAOS_ENABLED=true

Run it as a single Uvicorn process (`python main.py`). The chaos flags live in
process memory and /chaos/crash kills PID 1, so extra workers would break both.
"""

from __future__ import annotations

import os
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import APIRouter, BackgroundTasks, FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    PlatformCollector,
    ProcessCollector,
    generate_latest,
)

TRUTHY = {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_version: str = "dev"
    pod_name: str = "local"
    startup_delay_s: float = 5.0
    chaos_enabled: bool = False
    port: int = 8080
    message: str = "Hello from KubeHeal"

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            app_version=os.getenv("APP_VERSION", "dev"),
            pod_name=os.getenv("POD_NAME") or socket.gethostname(),
            startup_delay_s=float(os.getenv("STARTUP_DELAY_S", "5")),
            chaos_enabled=os.getenv("CHAOS_ENABLED", "false").strip().lower() in TRUTHY,
            port=int(os.getenv("PORT", "8080")),
            message=os.getenv("APP_MESSAGE", "Hello from KubeHeal"),
        )


class ChaosState:
    """In-memory fault flags. Safe only because there is one process per pod."""

    def __init__(self) -> None:
        self.unhealthy = False
        self.not_ready = False

    def clear(self) -> None:
        self.unhealthy = False
        self.not_ready = False


def create_app(
    settings: Settings | None = None,
    *,
    clock: Callable[[], float] = time.monotonic,
    exit_fn: Callable[[int], None] = os._exit,
) -> FastAPI:
    settings = settings or Settings.from_env()
    started_at = clock()
    chaos = ChaosState()

    def uptime() -> float:
        return clock() - started_at

    # Per-app registry, so tests can build many apps without duplicate-metric errors.
    registry = CollectorRegistry()
    ProcessCollector(registry=registry)
    PlatformCollector(registry=registry)
    requests_total = Counter(
        "kubeheal_http_requests_total",
        "HTTP requests handled, by route and status code.",
        ["method", "path", "status"],
        registry=registry,
    )
    request_seconds = Histogram(
        "kubeheal_http_request_duration_seconds",
        "HTTP request latency in seconds.",
        ["method", "path"],
        registry=registry,
    )
    info = Gauge(
        "kubeheal_info",
        "Build and pod information (always 1).",
        ["version", "pod"],
        registry=registry,
    )
    info.labels(version=settings.app_version, pod=settings.pod_name).set(1)
    healthy_gauge = Gauge("kubeheal_healthy", "1 if /healthz would return 200.", registry=registry)
    ready_gauge = Gauge("kubeheal_ready", "1 if /readyz would return 200.", registry=registry)
    healthy_gauge.set_function(lambda: 0 if chaos.unhealthy else 1)

    def is_ready() -> bool:
        return uptime() >= settings.startup_delay_s and not chaos.not_ready and not chaos.unhealthy

    ready_gauge.set_function(lambda: 1 if is_ready() else 0)

    app = FastAPI(
        title="KubeHeal",
        version=settings.app_version,
        description="Demo service for Kubernetes self-healing (liveness, readiness, ReplicaSet).",
    )
    app.state.settings = settings
    app.state.chaos = chaos

    @app.middleware("http")
    async def record_metrics(request: Request, call_next):
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = request.scope.get("route")
            # Use the route template, not the raw URL, to keep label cardinality bounded.
            path = getattr(route, "path", "unmatched")
            request_seconds.labels(request.method, path).observe(time.perf_counter() - start)
            requests_total.labels(request.method, path, str(status)).inc()

    @app.get("/")
    def root() -> dict:
        return {
            "message": settings.message,
            "pod": settings.pod_name,
            "version": settings.app_version,
            "uptime_s": round(uptime(), 1),
        }

    @app.get("/healthz")
    def healthz() -> JSONResponse:
        # Liveness: only "is this process able to serve?" Never check downstream deps here.
        if chaos.unhealthy:
            return JSONResponse({"status": "unhealthy"}, status_code=500)
        return JSONResponse({"status": "ok"})

    @app.get("/readyz")
    def readyz() -> JSONResponse:
        if uptime() < settings.startup_delay_s:
            return JSONResponse({"ready": False, "reason": "warming-up"}, status_code=503)
        # An unhealthy process must not receive traffic either. Readiness (every 3 s) drains it
        # long before liveness (3 x 5 s) restarts it, so users never hit the container being killed.
        if chaos.unhealthy:
            return JSONResponse({"ready": False, "reason": "unhealthy"}, status_code=503)
        if chaos.not_ready:
            return JSONResponse({"ready": False, "reason": "chaos-not-ready"}, status_code=503)
        return JSONResponse({"ready": True})

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)

    if settings.chaos_enabled:
        chaos_router = APIRouter(prefix="/chaos", tags=["chaos"])

        def accepted(action: str) -> JSONResponse:
            return JSONResponse({"chaos": action, "pod": settings.pod_name}, status_code=202)

        @chaos_router.post("/crash")
        def crash(background: BackgroundTasks) -> JSONResponse:
            # Exit after the 202 is sent, so the caller sees which pod is about to die.
            background.add_task(exit_fn, 1)
            return accepted("crash")

        @chaos_router.post("/unhealthy")
        def unhealthy() -> JSONResponse:
            chaos.unhealthy = True
            return accepted("unhealthy")

        @chaos_router.post("/not-ready")
        def not_ready() -> JSONResponse:
            chaos.not_ready = True
            return accepted("not-ready")

        @chaos_router.post("/recover")
        def recover() -> JSONResponse:
            chaos.clear()
            return accepted("recover")

        app.include_router(chaos_router)

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    # One process on purpose: see the module docstring.
    uvicorn.run(app, host="0.0.0.0", port=app.state.settings.port, workers=1)
