"""Guest sign-in behind GUEST_SIGN_IN: a typed name and email, for testing while Microsoft sign-in is unavailable."""
import pytest

from app import clock
from app.auth import COOKIE_NAME

from .conftest import ADMIN, ALICE, BASE, OWNER, Env


@pytest.fixture
def guest_env(tmp_path):
    environment = Env(tmp_path, guest_sign_in=True)
    yield environment
    clock.set_now(None)


def guest(env, name="Gita Guest", email="gita@example.com", client=None, next="/"):
    client = client or env.client()
    response = client.post("/auth/guest", json={"name": name, "email": email, "next": next})
    return client, response


def records(env):
    conn = env.db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM attendance WHERE removed_at IS NULL")]
    conn.close()
    return rows


# ----- the switch -----

def test_off_by_default(env):
    client = env.client()
    assert client.get("/auth/options").json() == {"guest": False}
    _, response = guest(env)
    assert response.status_code == 404
    assert COOKIE_NAME not in response.cookies
    login = client.get("/auth/login", params={"next": "/check-in"})
    assert login.headers["location"].startswith("https://login.example/authorize")


def test_on_login_offers_the_choice(guest_env):
    client = guest_env.client()
    assert client.get("/auth/options").json() == {"guest": True}
    login = client.get("/auth/login", params={"next": "/check-in"})
    assert login.status_code == 302 and login.headers["location"] == "/sign-in?next=/check-in"
    unsafe = client.get("/auth/login", params={"next": "//evil.example"})
    assert unsafe.headers["location"] == "/sign-in?next=/"
    microsoft = client.get("/auth/login", params={"next": "/", "method": "microsoft"})
    assert microsoft.headers["location"].startswith("https://login.example/authorize")


def test_microsoft_sign_in_still_works_when_on(guest_env):
    client = guest_env.sign_in(ALICE)
    assert client.get("/api/me").json()["organisation"] == "Fabrikam Inc"


# ----- signing in -----

def test_guest_signs_in_with_name_and_email(guest_env):
    client, response = guest(guest_env, name="  Gita   Guest ", email=" Gita@Example.COM ", next="/my-attendance")
    assert response.status_code == 200
    assert response.json() == {"next": "/my-attendance"}
    assert response.cookies.get(COOKIE_NAME)
    assert client.get("/api/me").json() == {
        "name": "Gita Guest", "email": "gita@example.com", "organisation": "Guest",
        "is_organiser": False, "is_admin": False,
    }


@pytest.mark.parametrize("body,field", [
    ({"name": "", "email": "gita@example.com"}, "name"),
    ({"name": "   ", "email": "gita@example.com"}, "name"),
    ({"name": "x" * 101, "email": "gita@example.com"}, "name"),
    ({"name": "Gita", "email": ""}, "email"),
    ({"name": "Gita", "email": "not-an-email"}, "email"),
    ({"name": "Gita", "email": "Gita <gita@example.com>"}, "email"),
])
def test_invalid_input_is_refused(guest_env, body, field):
    client = guest_env.client()
    response = client.post("/auth/guest", json=body)
    assert response.status_code == 422
    assert response.json()["error"] == "invalid_input"
    assert field in response.json()["fields"]
    assert client.get("/api/me").status_code == 401


def test_unsafe_next_becomes_home(guest_env):
    for unsafe in ("//evil.example", "https://evil.example", "/\\evil"):
        _, response = guest(guest_env, next=unsafe)
        assert response.json() == {"next": "/"}


def test_sign_out(guest_env):
    client, _ = guest(guest_env)
    assert client.post("/auth/logout").status_code == 204
    assert client.get("/api/me").status_code == 401


def test_guest_sessions_stop_working_when_switched_off(guest_env, tmp_path):
    client, _ = guest(guest_env)
    cookie = client.cookies.get(COOKIE_NAME)
    off = Env(tmp_path, guest_sign_in=False)  # same database, switch now off
    later = off.client()
    later.cookies.set(COOKIE_NAME, cookie, domain="attendance.test")
    assert later.get("/api/me").status_code == 401


# ----- check-in -----

@pytest.fixture
def live_session(guest_env):
    organiser = guest_env.organiser_client(OWNER)
    session = guest_env.create_session(organiser)
    guest_env.new_qr(organiser, session["id"], minutes=10)
    return organiser, session


def test_scan_then_guest_sign_in_records_attendance(guest_env, live_session):
    organiser, session = live_session
    client = guest_env.client()
    scan = guest_env.scan(client, guest_env.token(session["id"]))
    assert scan.headers["location"] == "/auth/login?next=/check-in"
    assert client.get("/auth/login", params={"next": "/check-in"}).headers["location"] == "/sign-in?next=/check-in"
    _, response = guest(guest_env, client=client, next="/check-in")
    assert response.json() == {"next": "/check-in"}
    assert client.get("/api/check-in").status_code == 200
    assert client.post("/api/check-in", json={}).status_code == 201
    [row] = records(guest_env)
    assert (row["name"], row["email"], row["match_email"], row["organisation"], row["source"]) == (
        "Gita Guest", "gita@example.com", "gita@example.com", "Guest", "scan")
    listed = organiser.get(f"/api/sessions/{session['id']}/attendance").json()
    assert "Gita Guest" in str(listed)
    history = client.get("/api/me/attendance").json()["attended"]
    assert [h["session"]["id"] for h in history] == [session["id"]]


def test_same_email_twice_is_already_marked(guest_env, live_session):
    _, session = live_session
    for attempt in range(2):
        client = guest_env.client()
        guest_env.scan(client, guest_env.token(session["id"]))
        guest(guest_env, email="GITA@example.com" if attempt else "gita@example.com", client=client)
        response = client.post("/api/check-in", json={})
        assert response.status_code == (201 if attempt == 0 else 409)
    assert len(records(guest_env)) == 1


def test_guest_and_microsoft_account_with_same_email_count_once(guest_env, live_session):
    _, session = live_session
    assert guest_env.attend(ALICE, session["id"]).status_code == 201
    client = guest_env.client()
    guest_env.scan(client, guest_env.token(session["id"]))
    guest(guest_env, email="alice@fabrikam.com", client=client)
    assert client.post("/api/check-in", json={}).status_code == 409
    assert len(records(guest_env)) == 1


# ----- roles by typed email -----

def test_guest_with_admin_email_is_admin_but_entry_stays_unbound(guest_env):
    client, _ = guest(guest_env, name="Ada", email="Admin@Contoso.com")
    me = client.get("/api/me").json()
    assert me["is_admin"] and me["is_organiser"]
    assert client.get("/api/admin/people").status_code == 200
    conn = guest_env.db()
    row = conn.execute("SELECT object_id FROM people WHERE email = 'admin@contoso.com'").fetchone()
    conn.close()
    assert row["object_id"] is None
    # The real Microsoft account still binds to the entry afterwards.
    real = guest_env.sign_in(ADMIN)
    assert real.get("/api/me").json()["is_admin"]
    conn = guest_env.db()
    row = conn.execute("SELECT object_id FROM people WHERE email = 'admin@contoso.com'").fetchone()
    conn.close()
    assert row["object_id"] == ADMIN.object_id


def test_guest_organiser_can_run_a_session(guest_env):
    admin = guest_env.sign_in(ADMIN)
    assert admin.post("/api/admin/people", json={"email": "olu@contoso.com", "role": "organiser"}).status_code == 201
    client, _ = guest(guest_env, name="Olu", email="olu@contoso.com")
    assert client.get("/api/me").json()["is_organiser"]
    session = guest_env.create_session(client)
    guest_env.new_qr(client, session["id"])
    assert client.get(f"/api/sessions/{session['id']}").status_code == 200


def test_guest_without_a_role_is_an_attendee(guest_env):
    client, _ = guest(guest_env)
    assert client.get("/api/sessions").status_code == 403
    assert client.get("/api/admin/people").status_code == 403
