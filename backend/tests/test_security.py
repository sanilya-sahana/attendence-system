"""Origin check, headers, and test-only routes kept out of the real app (spec 3.10)."""
import logging

import pytest

from app.main import create_app

from .conftest import ALICE, BASE

EXPECTED_HEADERS = {
    "content-security-policy": "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'",
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
    "permissions-policy": "geolocation=(self), camera=()",
}


@pytest.mark.parametrize("method,path", [
    ("post", "/api/sessions"),
    ("patch", "/api/sessions/1"),
    ("put", "/api/sessions/1/expected"),
    ("delete", "/api/sessions/1"),
    ("post", "/api/check-in"),
    ("post", "/auth/logout"),
    ("post", "/auth/guest"),
])
@pytest.mark.parametrize("origin", [None, "https://evil.example", "http://attendance.test"])
def test_state_changing_requests_need_our_origin(env, method, path, origin):
    client = env.sign_in(ALICE)
    headers = {"Origin": origin} if origin else {}
    client.headers.pop("Origin")
    response = getattr(client, method)(path, headers=headers)
    assert response.status_code == 403
    assert response.json()["error"] == "bad_origin"


TUNNEL = {"Host": "localhost:5173", "X-Forwarded-Host": "attendance.test", "X-Forwarded-Proto": "https"}


def test_tunnel_rewritten_origin_is_accepted(env):
    """Dev tunnels turn our Origin into the local address and keep ours in X-Forwarded-Host."""
    client = env.sign_in(ALICE)
    client.headers.pop("Origin")
    response = client.post("/auth/logout", headers={**TUNNEL, "Origin": "http://localhost:5173"})
    assert response.status_code == 204


@pytest.mark.parametrize("headers", [
    {**TUNNEL, "Origin": "https://evil.example"},                 # another site, through the tunnel
    {**TUNNEL, "Origin": "http://localhost:8000"},                # not the address the tunnel forwards to
    {**TUNNEL, "Origin": "https://localhost:5173"},
    {**TUNNEL},                                                   # no Origin
    {**TUNNEL, "X-Forwarded-Host": "evil.example", "Origin": "http://localhost:5173"},  # not our address
    {"Host": "localhost:5173", "Origin": "http://localhost:5173"},  # no proxy in front
])
def test_other_origins_still_refused_behind_a_tunnel(env, headers):
    client = env.sign_in(ALICE)
    client.headers.pop("Origin")
    response = client.post("/api/check-in", headers=headers)
    assert response.status_code == 403
    assert response.json()["error"] == "bad_origin"


def test_get_requests_need_no_origin(env):
    client = env.sign_in(ALICE)
    client.headers.pop("Origin")
    assert client.get("/api/me").status_code == 200


@pytest.mark.parametrize("path", ["/api/me", "/", "/sessions", "/auth/login"])
def test_security_headers(env, path):
    response = env.client().get(path)
    for name, value in EXPECTED_HEADERS.items():
        assert response.headers[name] == value


def all_paths(routes) -> list[str]:
    """Every route path, including those inside included routers (FastAPI nests them)."""
    paths = []
    for route in routes:
        if hasattr(route, "original_router"):
            paths += all_paths(route.original_router.routes)
        else:
            paths.append(route.path)
    return paths


def test_real_app_has_no_test_routes(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "real.db"))
    monkeypatch.setenv("APP_BASE_URL", "http://localhost:5173")
    paths = all_paths(create_app().routes)
    assert "/api/check-in" in paths and "/s/{token}" in paths  # the walk sees nested routes
    assert not [p for p in paths if p.startswith(("/__fake", "/__test"))]


def test_e2e_app_does_have_them(tmp_path, monkeypatch):
    """Guards the check above: the same walk finds the fake routes in the test-only server."""
    import importlib
    monkeypatch.setenv("E2E_DATABASE_PATH", str(tmp_path / "e2e-check.db"))
    from app import clock
    try:
        e2e = importlib.import_module("tests.e2e_app")
        paths = all_paths(e2e.app.routes)
        assert "/__fake/authorize" in paths and "/__test/reset" in paths
        assert paths[-1] == "/{path:path}"  # the frontend catch-all stays last
    finally:
        clock.set_now(None)


def test_unknown_api_path_is_json_404(env):
    response = env.client().get("/api/nothing-here")
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"


def test_frontend_index_served_for_app_routes(env):
    dist = env.settings.frontend_dist
    dist.mkdir()
    (dist / "index.html").write_text("<!doctype html><title>QR Attendance</title>")
    response = env.client().get("/sessions/4")
    assert response.status_code == 200
    assert "QR Attendance" in response.text


def test_frontend_path_traversal_blocked(env, tmp_path):
    dist = env.settings.frontend_dist
    dist.mkdir()
    (dist / "index.html").write_text("index")
    (tmp_path / "secret.txt").write_text("secret")
    response = env.client().get("/..%2Fsecret.txt")
    assert "secret" not in response.text
