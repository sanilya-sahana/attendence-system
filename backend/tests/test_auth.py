"""Sign-in, browser sessions and the cookie (AUTH-1 to AUTH-4, spec 3.2 and 3.10)."""
import hashlib
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest

from app.auth import COOKIE_NAME, safe_next

from .conftest import ADMIN, ALICE, BASE, PERSONAL


def test_sign_in_shows_name_email_and_organisation(env):
    client = env.sign_in(ALICE)
    me = client.get("/api/me").json()
    assert me == {
        "name": "Alice Attendee", "email": "alice@fabrikam.com", "organisation": "Fabrikam Inc",
        "is_organiser": False, "is_admin": False,
    }


def test_not_signed_in(env):
    response = env.client().get("/api/me")
    assert response.status_code == 401
    assert response.json()["error"] == "not_signed_in"


def test_personal_account_refused(env):
    client = env.client()
    start = client.get("/auth/login")
    state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
    done = client.get("/auth/callback", params={"code": PERSONAL.object_id, "state": state})
    assert done.headers["location"] == "/?error=personal_account"
    assert client.get("/api/me").status_code == 401


def test_state_mismatch_fails(env):
    client = env.client()
    client.get("/auth/login")
    done = client.get("/auth/callback", params={"code": ALICE.object_id, "state": "wrong"})
    assert done.headers["location"] == "/?error=sign_in_failed"


def test_microsoft_error_fails(env):
    client = env.client()
    start = client.get("/auth/login")
    state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
    done = client.get("/auth/callback", params={"error": "consent_required", "state": state})
    assert done.headers["location"] == "/?error=sign_in_failed"


def test_callback_without_login_fails(env):
    done = env.client().get("/auth/callback", params={"code": ALICE.object_id, "state": "x"})
    assert done.headers["location"] == "/?error=sign_in_failed"


def test_cookie_flags_and_hash_only_stored(env):
    client = env.sign_in(ALICE)
    cookie_header = client.last_callback.headers["set-cookie"]
    assert "HttpOnly" in cookie_header
    assert "SameSite=lax" in cookie_header or "samesite=lax" in cookie_header.lower()
    assert "Secure" in cookie_header
    assert "Max-Age=604800" in cookie_header  # 7 days
    token = client.cookies.get(COOKIE_NAME)
    conn = env.db()
    hashes = [r["id_hash"] for r in conn.execute("SELECT id_hash FROM browser_sessions")]
    conn.close()
    assert token not in hashes
    assert hashlib.sha256(token.encode()).hexdigest() in hashes


def test_no_secure_flag_on_plain_http(tmp_path):
    from fastapi.testclient import TestClient
    from app.config import Settings
    from app.main import create_app
    from .fakes import FakeEntra, FakeGraph

    app = create_app(Settings(app_base_url="http://localhost:5173", database_path=str(tmp_path / "x.db"),
                              frontend_dist=tmp_path), entra=FakeEntra(), graph=FakeGraph())
    response = TestClient(app, follow_redirects=False).get("/auth/login")
    assert "Secure" not in response.headers["set-cookie"]
    assert "Max-Age=1800" in response.headers["set-cookie"]  # 30 minutes before sign-in


def test_new_cookie_value_at_sign_in(env):
    client = env.client()
    client.get("/auth/login")
    before = client.cookies.get(COOKIE_NAME)
    env.sign_in(ALICE, client)
    assert client.cookies.get(COOKIE_NAME) != before


def test_signed_in_session_lasts_seven_days(env):
    client = env.sign_in(ALICE)
    env.clock.advance(days=6, hours=23)
    assert client.get("/api/me").status_code == 200
    env.clock.advance(hours=2)
    assert client.get("/api/me").status_code == 401


def test_expired_sessions_deleted_at_sign_in(env):
    env.sign_in(ALICE)
    env.clock.advance(days=8)
    env.sign_in(ADMIN)
    conn = env.db()
    count = conn.execute("SELECT COUNT(*) FROM browser_sessions").fetchone()[0]
    conn.close()
    assert count == 1


def test_logout_deletes_session_and_clears_cookie(env):
    client = env.sign_in(ALICE)
    response = client.post("/auth/logout")
    assert response.status_code == 204
    assert 'qa_session=""' in response.headers["set-cookie"] or "Max-Age=0" in response.headers["set-cookie"]
    conn = env.db()
    assert conn.execute("SELECT COUNT(*) FROM browser_sessions").fetchone()[0] == 0
    conn.close()


def test_next_path_followed_after_sign_in(env):
    client = env.sign_in(ALICE, next="/my-attendance")
    assert client.last_callback.headers["location"] == "/my-attendance"


@pytest.mark.parametrize("value,expected", [
    ("/check-in", "/check-in"),
    ("/sessions/4?x=1", "/sessions/4?x=1"),
    ("//evil.example", "/"),
    ("https://evil.example", "/"),
    ("\\evil", "/"),
    ("/\\evil.example", "/"),
    ("", "/"),
    (None, "/"),
    ("/a b", "/"),
])
def test_safe_next(value, expected):
    assert safe_next(value) == expected


def test_open_redirect_blocked_end_to_end(env):
    client = env.sign_in(ALICE, next="//evil.example")
    assert client.last_callback.headers["location"] == "/"


def test_graph_failure_falls_back_to_email_domain(env):
    env.graph.fail = True
    client = env.sign_in(ALICE)
    me = client.get("/api/me").json()
    assert me["organisation"] == "fabrikam.com"
    conn = env.db()
    row = conn.execute("SELECT match_email FROM browser_sessions").fetchone()
    conn.close()
    assert row["match_email"] is None  # verified domains unknown


def test_tenant_cache_reused_within_24_hours(env):
    env.sign_in(ALICE)
    env.sign_in(ALICE)
    assert env.graph.calls == 1
    env.clock.advance(hours=25)
    env.sign_in(ALICE)
    assert env.graph.calls == 2


def test_no_tokens_stored(env):
    env.sign_in(ALICE)
    conn = env.db()
    dump = "\n".join(conn.iterdump())
    conn.close()
    assert "token-for-" not in dump


def test_missing_entra_configuration_fails_clearly(tmp_path, caplog):
    from fastapi.testclient import TestClient
    from app.config import Settings
    from app.main import create_app

    app = create_app(Settings(app_base_url="http://localhost:5173", database_path=str(tmp_path / "x.db"),
                              frontend_dist=tmp_path))
    response = TestClient(app, follow_redirects=False).get("/auth/login")
    assert response.headers["location"] == "/?error=sign_in_failed"
    assert "ENTRA_CLIENT_ID and ENTRA_CLIENT_SECRET must be set" in caplog.text
