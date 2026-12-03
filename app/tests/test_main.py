import pytest
from fastapi.testclient import TestClient

from main import Settings, create_app


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def make_client(clock=None, exit_calls=None, **overrides) -> TestClient:
    settings = Settings(
        **{"app_version": "abc1234", "pod_name": "kubeheal-test-pod", "startup_delay_s": 0, **overrides}
    )
    kwargs = {}
    if clock is not None:
        kwargs["clock"] = clock
    if exit_calls is not None:
        kwargs["exit_fn"] = exit_calls.append
    return TestClient(create_app(settings, **kwargs))


@pytest.fixture
def client() -> TestClient:
    return make_client()


@pytest.fixture
def chaos_client() -> TestClient:
    return make_client(chaos_enabled=True)


# --- GET / -----------------------------------------------------------------


def test_root_reports_pod_version_and_uptime():
    clock = FakeClock()
    c = make_client(clock=clock)
    clock.advance(12.34)
    body = c.get("/").json()
    assert body["pod"] == "kubeheal-test-pod"
    assert body["version"] == "abc1234"
    assert body["uptime_s"] == 12.3
    assert "message" in body


# --- probes ----------------------------------------------------------------


def test_healthz_ok(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_readyz_ok_after_startup(client):
    r = client.get("/readyz")
    assert r.status_code == 200
    assert r.json() == {"ready": True}


def test_readyz_503_during_startup_delay_then_200():
    clock = FakeClock()
    c = make_client(clock=clock, startup_delay_s=5)
    r = c.get("/readyz")
    assert r.status_code == 503
    assert r.json()["reason"] == "warming-up"
    # Liveness must stay green while warming up, or the pod would be killed during startup.
    assert c.get("/healthz").status_code == 200

    clock.advance(4.9)
    assert c.get("/readyz").status_code == 503
    clock.advance(0.1)
    assert c.get("/readyz").status_code == 200


# --- chaos gating ----------------------------------------------------------


@pytest.mark.parametrize("action", ["crash", "unhealthy", "not-ready", "recover"])
def test_chaos_routes_404_when_disabled(action):
    exits: list[int] = []
    c = make_client(exit_calls=exits)
    assert c.post(f"/chaos/{action}").status_code == 404
    assert exits == []
    assert c.get("/healthz").status_code == 200
    assert c.get("/readyz").status_code == 200


def test_settings_from_env_defaults(monkeypatch):
    for var in ["APP_VERSION", "POD_NAME", "STARTUP_DELAY_S", "CHAOS_ENABLED", "PORT", "APP_MESSAGE"]:
        monkeypatch.delenv(var, raising=False)
    s = Settings.from_env()
    assert s.chaos_enabled is False
    assert s.startup_delay_s == 5
    assert s.port == 8080
    assert s.app_version == "dev"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("true", True),
        ("TRUE", True),
        ("1", True),
        ("yes", True),
        ("false", False),
        ("", False),
        ("nope", False),
    ],
)
def test_settings_from_env_chaos_flag(monkeypatch, raw, expected):
    monkeypatch.setenv("CHAOS_ENABLED", raw)
    monkeypatch.setenv("POD_NAME", "kubeheal-abc")
    monkeypatch.setenv("PORT", "9090")
    s = Settings.from_env()
    assert s.chaos_enabled is expected
    assert s.pod_name == "kubeheal-abc"
    assert s.port == 9090


# --- chaos behaviour -------------------------------------------------------


def test_chaos_crash_returns_202_then_exits_with_1():
    exits: list[int] = []
    c = make_client(exit_calls=exits, chaos_enabled=True)
    r = c.post("/chaos/crash")
    assert r.status_code == 202
    assert r.json() == {"chaos": "crash", "pod": "kubeheal-test-pod"}
    assert exits == [1]


def test_chaos_unhealthy_fails_liveness_and_drains_traffic(chaos_client):
    assert chaos_client.post("/chaos/unhealthy").status_code == 202
    assert chaos_client.get("/healthz").status_code == 500
    # Also not ready, so the Service stops routing here before the kubelet kills the container.
    r = chaos_client.get("/readyz")
    assert r.status_code == 503
    assert r.json()["reason"] == "unhealthy"


def test_chaos_not_ready_fails_readiness_only(chaos_client):
    assert chaos_client.post("/chaos/not-ready").status_code == 202
    r = chaos_client.get("/readyz")
    assert r.status_code == 503
    assert r.json()["reason"] == "chaos-not-ready"
    assert chaos_client.get("/healthz").status_code == 200


def test_chaos_recover_clears_both_flags(chaos_client):
    chaos_client.post("/chaos/unhealthy")
    chaos_client.post("/chaos/not-ready")
    assert chaos_client.post("/chaos/recover").status_code == 202
    assert chaos_client.get("/healthz").status_code == 200
    assert chaos_client.get("/readyz").status_code == 200


def test_chaos_crash_get_not_allowed(chaos_client):
    assert chaos_client.get("/chaos/crash").status_code == 405


# --- metrics ---------------------------------------------------------------


def test_metrics_exposes_prometheus_text(client):
    client.get("/")
    client.get("/healthz")
    r = client.get("/metrics")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    text = r.text
    assert 'kubeheal_http_requests_total{method="GET",path="/",status="200"} 1.0' in text
    assert 'kubeheal_http_requests_total{method="GET",path="/healthz",status="200"} 1.0' in text
    assert 'kubeheal_info{pod="kubeheal-test-pod",version="abc1234"} 1.0' in text
    assert "kubeheal_http_request_duration_seconds_bucket" in text
    assert "process_cpu_seconds_total" in text or "python_info" in text


def test_metrics_track_probe_state_and_failures(chaos_client):
    chaos_client.post("/chaos/unhealthy")
    chaos_client.post("/chaos/not-ready")
    chaos_client.get("/healthz")
    text = chaos_client.get("/metrics").text
    assert "kubeheal_healthy 0.0" in text
    assert "kubeheal_ready 0.0" in text
    assert 'kubeheal_http_requests_total{method="GET",path="/healthz",status="500"} 1.0' in text


def test_unknown_path_uses_bounded_label(client):
    client.get("/does-not-exist/123")
    text = client.get("/metrics").text
    assert 'path="unmatched",status="404"' in text
    assert "does-not-exist" not in text
