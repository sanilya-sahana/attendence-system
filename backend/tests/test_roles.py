"""People, roles and access (ROLE-1 to ROLE-4, spec 2.2 and 3.3)."""
from dataclasses import replace

import pytest

from app.main import create_app

from .conftest import ADMIN, ALICE, MALLORY, OTHER_ORGANISER, OWNER


def people(env):
    conn = env.db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM people ORDER BY id")]
    conn.close()
    return rows


# ---------- Config admins ----------

def test_config_admins_synced_at_startup(env):
    assert [(r["email"], r["role"], r["source"]) for r in people(env)] == [("admin@contoso.com", "admin", "config")]


def test_config_admin_sync_adds_and_removes(env):
    create_app(replace(env.settings, admin_emails=("new@contoso.com",)), entra=env.entra, graph=env.graph)
    assert [(r["email"], r["source"]) for r in people(env)] == [("new@contoso.com", "config")]


def test_config_admin_binds_at_sign_in(env):
    me = env.sign_in(ADMIN).get("/api/me").json()
    assert me["is_admin"] and me["is_organiser"]
    row = people(env)[0]
    assert row["object_id"] == ADMIN.object_id and row["organisation"] == "Contoso Ltd"


def test_attendee_has_no_roles(env):
    me = env.sign_in(ALICE).get("/api/me").json()
    assert not me["is_admin"] and not me["is_organiser"]


# ---------- Adding, binding and removing ----------

def test_add_organiser_waits_for_first_sign_in_then_binds(env):
    admin = env.sign_in(ADMIN)
    added = admin.post("/api/admin/people", json={"email": " Olu@Contoso.com ", "role": "organiser"}).json()
    assert added["email"] == "olu@contoso.com" and added["bound"] is False and added["added_by"] == "Ada Admin <admin@contoso.com>"
    owner = env.sign_in(OWNER)
    assert owner.get("/api/me").json()["is_organiser"] is True
    listed = {p["email"]: p for p in admin.get("/api/admin/people").json()["people"]}
    assert listed["olu@contoso.com"]["bound"] is True
    assert listed["olu@contoso.com"]["name"] == "Olu Owner"
    assert listed["olu@contoso.com"]["organisation"] == "Contoso Ltd"


def test_binds_on_next_request_when_already_signed_in(env):
    owner = env.sign_in(OWNER)
    assert owner.get("/api/me").json()["is_organiser"] is False
    env.sign_in(ADMIN).post("/api/admin/people", json={"email": "olu@contoso.com", "role": "organiser"})
    assert owner.get("/api/me").json()["is_organiser"] is True


def test_unverified_email_does_not_bind(env):
    """Mallory's tenant has not verified contoso.com, so her olu@contoso.com email binds nothing."""
    env.sign_in(ADMIN).post("/api/admin/people", json={"email": "olu@contoso.com", "role": "admin"})
    mallory = env.sign_in(MALLORY)
    assert mallory.get("/api/me").json()["is_admin"] is False
    assert [p for p in people(env) if p["email"] == "olu@contoso.com"][0]["object_id"] is None


def test_no_binding_when_graph_fails(env):
    env.sign_in(ADMIN).post("/api/admin/people", json={"email": "olu@contoso.com", "role": "organiser"})
    env.graph.fail = True
    env.clock.advance(days=2)  # past the tenant cache
    assert env.sign_in(OWNER).get("/api/me").json()["is_organiser"] is False


def test_entry_bound_to_another_account_left_alone(env):
    env.sign_in(ADMIN).post("/api/admin/people", json={"email": "olu@contoso.com", "role": "organiser"})
    env.sign_in(OWNER)
    from .fakes import Account, CONTOSO
    impostor = Account(CONTOSO, "oid-second-olu", "Second Olu", "olu@contoso.com")
    env.entra.register(impostor)
    assert env.sign_in(impostor).get("/api/me").json()["is_organiser"] is False
    assert people(env)[1]["object_id"] == OWNER.object_id


def test_bad_email_and_role(env):
    admin = env.sign_in(ADMIN)
    response = admin.post("/api/admin/people", json={"email": "not-an-email", "role": "boss"})
    assert response.status_code == 422
    assert set(response.json()["fields"]) == {"email", "role"}


def test_duplicate_person(env):
    admin = env.sign_in(ADMIN)
    admin.post("/api/admin/people", json={"email": "olu@contoso.com", "role": "organiser"})
    response = admin.post("/api/admin/people", json={"email": "OLU@contoso.com", "role": "organiser"})
    assert response.status_code == 409 and response.json()["error"] == "duplicate_person"
    assert admin.post("/api/admin/people", json={"email": "olu@contoso.com", "role": "admin"}).status_code == 201


def test_config_admin_cannot_be_removed(env):
    admin = env.sign_in(ADMIN)
    config_id = people(env)[0]["id"]
    admin.post("/api/admin/people", json={"email": "olu@contoso.com", "role": "admin"})
    response = admin.delete(f"/api/admin/people/{config_id}")
    assert response.status_code == 409 and response.json()["error"] == "config_admin"


def test_last_admin_cannot_be_removed(env):
    # No config admins: one app admin is the last admin.
    app = create_app(replace(env.settings, admin_emails=()), entra=env.entra, graph=env.graph)
    env.app = app
    env.make_organiser(OWNER, role="admin")
    owner = env.sign_in(OWNER)
    [row] = [p for p in people(env) if p["role"] == "admin"]
    response = owner.delete(f"/api/admin/people/{row['id']}")
    assert response.status_code == 409 and response.json()["error"] == "last_admin"


def test_removed_organiser_loses_access_at_once_and_sessions_stay(env):
    admin = env.sign_in(ADMIN)
    added = admin.post("/api/admin/people", json={"email": "olu@contoso.com", "role": "organiser"}).json()
    owner = env.sign_in(OWNER)
    session = env.create_session(owner)
    assert admin.delete(f"/api/admin/people/{added['id']}").status_code == 204
    assert owner.get("/api/sessions").status_code == 403
    assert owner.get(f"/api/sessions/{session['id']}").status_code == 403
    assert admin.get(f"/api/sessions/{session['id']}").status_code == 200
    # Given the role back, the owner regains access.
    admin.post("/api/admin/people", json={"email": "olu@contoso.com", "role": "organiser"})
    assert owner.get(f"/api/sessions/{session['id']}").status_code == 200


def test_unknown_person(env):
    assert env.sign_in(ADMIN).delete("/api/admin/people/999").status_code == 404


# ---------- Every endpoint for every kind of person ----------

ACCESS = [
    # method, path, json, owner status, admin status
    ("get", "/api/sessions", None, 200, 200),
    ("post", "/api/sessions", "SESSION", 201, 201),
    ("get", "/api/sessions/{id}", None, 200, 200),
    ("patch", "/api/sessions/{id}", "SESSION", 200, 200),
    ("delete", "/api/sessions/{id}", None, 204, 204),
    ("post", "/api/sessions/{id}/qr", {"minutes": 10}, 201, 201),
    ("get", "/api/sessions/{id}/qr", None, 200, 200),
    ("delete", "/api/sessions/{id}/qr", None, 204, 204),
    ("get", "/api/sessions/{id}/attendance", None, 200, 200),
    ("get", "/api/sessions/{id}/attendance.csv", None, 200, 200),
    ("post", "/api/sessions/{id}/attendance", {"name": "Ana", "email": "ana@fabrikam.com"}, 201, 201),
    ("delete", "/api/sessions/{id}/attendance/{record}", None, 204, 204),
    ("get", "/api/sessions/{id}/expected", None, 200, 200),
    ("put", "/api/sessions/{id}/expected", {"emails": ["a@x.com"]}, 200, 200),
    ("get", "/api/admin/people", None, 403, 200),
    ("post", "/api/admin/people", {"email": "new@contoso.com", "role": "organiser"}, 403, 201),
]
SESSION_BODY = {"title": "T", "starts_at": "2027-01-12T09:00", "ends_at": "2027-01-12T10:00", "time_zone": "UTC"}


@pytest.mark.parametrize("method,path,body,owner_status,admin_status", ACCESS)
@pytest.mark.parametrize("actor", ["attendee", "other_organiser", "owner", "admin"])
def test_access(env, actor, method, path, body, owner_status, admin_status):
    owner = env.organiser_client(OWNER)
    session = env.create_session(owner)
    env.new_qr(owner, session["id"])
    env.attend(ALICE, session["id"])
    record_id = owner.get(f"/api/sessions/{session['id']}/attendance").json()["present"][0]["id"]
    clients = {
        "attendee": lambda: env.sign_in(ALICE),
        "other_organiser": lambda: env.organiser_client(OTHER_ORGANISER),
        "owner": lambda: owner,
        "admin": lambda: env.sign_in(ADMIN),
    }
    client = clients[actor]()
    url = path.format(id=session["id"], record=record_id)
    kwargs = {"json": SESSION_BODY if body == "SESSION" else body} if body is not None else {}
    response = getattr(client, method)(url, **kwargs)

    if actor == "admin":
        expected = admin_status
    elif actor == "owner":
        expected = owner_status
    elif actor == "other_organiser":
        # Another organiser may list and create their own sessions, nothing of this one.
        expected = owner_status if (path, method) in {("/api/sessions", "get"), ("/api/sessions", "post")} else 403
    else:
        expected = 403
    assert response.status_code == expected, (actor, method, url, response.text)


def test_admin_screen_endpoints_need_admin(env):
    target = people(env)[0]["id"]
    for client in (env.sign_in(ALICE), env.organiser_client(OWNER)):
        assert client.delete(f"/api/admin/people/{target}").status_code == 403
