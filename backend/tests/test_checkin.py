"""Check-in rules (CHK-1 to CHK-5, QR-5): the server never accepts an expired or duplicate scan."""
import sqlite3
import threading

import pytest

from .conftest import ALICE, BOB, CAROL


@pytest.fixture
def setup(env):
    organiser = env.organiser_client()
    session = env.create_session(organiser)
    env.new_qr(organiser, session["id"], minutes=10)
    return organiser, session


def records(env, active_only=True):
    conn = env.db()
    sql = "SELECT * FROM attendance" + (" WHERE removed_at IS NULL" if active_only else "")
    rows = [dict(r) for r in conn.execute(sql)]
    conn.close()
    return rows


def pending(env, client):
    conn = env.db()
    from app.auth import COOKIE_NAME, hash_token
    row = conn.execute("SELECT pending_qr_id FROM browser_sessions WHERE id_hash = ?",
                       (hash_token(client.cookies.get(COOKIE_NAME)),)).fetchone()
    conn.close()
    return row["pending_qr_id"]


def test_signed_out_scan_then_sign_in_records(env, setup):
    _, session = setup
    client = env.client()
    first = env.scan(client, env.token(session["id"]))
    assert first.headers["location"] == "/auth/login?next=/check-in"
    env.sign_in(ALICE, client, next="/check-in")
    assert client.last_callback.headers["location"] == "/check-in"
    info = client.get("/api/check-in").json()
    assert info == {"session": {"id": session["id"], "title": "Quarterly safety briefing",
                                "starts_at": session["starts_at"], "ends_at": session["ends_at"],
                                "time_zone": "Europe/London"}, "location_required": False}
    response = client.post("/api/check-in", json={})
    assert response.status_code == 201
    body = response.json()
    assert body["recorded_at"].startswith("2027-01-12T09:00") and body["name"] == "Alice Attendee"
    assert body["session"]["title"] == "Quarterly safety briefing"
    [row] = records(env)
    assert (row["name"], row["email"], row["organisation"], row["source"]) == (
        "Alice Attendee", "alice@fabrikam.com", "Fabrikam Inc", "scan")


def test_signed_in_scan_goes_straight_to_check_in(env, setup):
    _, session = setup
    client = env.sign_in(ALICE)
    assert env.scan(client, env.token(session["id"])).headers["location"] == "/check-in"
    assert client.post("/api/check-in").status_code == 201


def test_unknown_token(env, setup):
    assert env.scan(env.client(), "nope").headers["location"] == "/check-in?error=invalid"


def test_code_expired_at_scan_time(env, setup):
    _, session = setup
    env.clock.advance(minutes=10)
    assert env.scan(env.client(), env.token(session["id"])).headers["location"] == "/check-in?error=expired"
    assert records(env) == []


def test_code_cancelled_at_scan_time(env, setup):
    organiser, session = setup
    token = env.token(session["id"])
    organiser.delete(f"/api/sessions/{session['id']}/qr")
    assert env.scan(env.client(), token).headers["location"] == "/check-in?error=expired"


def test_expired_during_sign_in_is_honoured_within_ten_minutes(env, setup):
    _, session = setup
    env.clock.advance(minutes=9)  # code valid for one more minute
    client = env.client()
    env.scan(client, env.token(session["id"]))
    env.clock.advance(minutes=9, seconds=59)  # code expired 8m59s ago; scan was 9m59s ago
    env.sign_in(ALICE, client, next="/check-in")
    assert client.post("/api/check-in").status_code == 201


def test_scan_window_closes_after_ten_minutes(env, setup):
    _, session = setup
    client = env.client()
    env.scan(client, env.token(session["id"]))
    env.clock.advance(minutes=10, seconds=1)
    env.sign_in(ALICE, client, next="/check-in")
    response = client.post("/api/check-in")
    assert response.status_code == 410 and response.json()["error"] == "scan_timed_out"
    assert pending(env, client) is None
    assert records(env) == []


def test_replaced_code_still_honoured_for_earlier_scan(env, setup):
    organiser, session = setup
    client = env.client()
    env.scan(client, env.token(session["id"]))
    env.clock.advance(minutes=1)
    env.new_qr(organiser, session["id"])
    env.sign_in(ALICE, client, next="/check-in")
    assert client.post("/api/check-in").status_code == 201


def test_second_check_in_is_already_marked_with_original_time(env, setup):
    _, session = setup
    assert env.attend(ALICE, session["id"]).status_code == 201
    env.clock.advance(minutes=2)
    response = env.attend(ALICE, session["id"])
    assert response.status_code == 409
    body = response.json()
    assert body["error"] == "already_marked"
    assert body["recorded_at"].startswith("2027-01-12T09:00")
    assert body["session"]["time_zone"] == "Europe/London"
    assert len(records(env)) == 1


def test_simultaneous_check_ins_make_one_record(env, setup):
    _, session = setup
    clients = [env.scan_and_sign_in(ALICE, session["id"]) for _ in range(6)]
    barrier = threading.Barrier(len(clients))
    statuses = []

    def go(client):
        barrier.wait()
        statuses.append(client.post("/api/check-in").status_code)

    threads = [threading.Thread(target=go, args=(c,)) for c in clients]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(statuses) == [201] + [409] * 5
    assert len(records(env)) == 1


def test_database_rejects_duplicates_directly(env, setup):
    _, session = setup
    env.attend(ALICE, session["id"])
    conn = env.db()
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO attendance (session_id, source, tenant_id, object_id, name, recorded_at) "
            "VALUES (?, 'scan', ?, ?, 'x', 'now')", (session["id"], ALICE.tenant_id, ALICE.object_id))
    conn.close()


def test_manual_entry_with_same_verified_email_counts_as_recorded(env, setup):
    organiser, session = setup
    conn = env.db()
    conn.execute(
        "INSERT INTO attendance (session_id, source, name, email, match_email, recorded_at, added_by) "
        "VALUES (?, 'manual', 'Alice A', 'alice@fabrikam.com', 'alice@fabrikam.com', '2027-01-12T08:55:00.000000Z', 'x')",
        (session["id"],))
    conn.close()
    response = env.attend(ALICE, session["id"])
    assert response.status_code == 409
    assert response.json()["recorded_at"] == "2027-01-12T08:55:00.000000Z"


def test_manual_entry_ignored_without_verified_email(env, setup):
    _, session = setup
    env.graph.fail = True  # verified domains unknown, so no verified email
    conn = env.db()
    conn.execute(
        "INSERT INTO attendance (session_id, source, name, email, match_email, recorded_at, added_by) "
        "VALUES (?, 'manual', 'Bob', 'bob@fabrikam.com', 'bob@fabrikam.com', '2027-01-12T08:55:00.000000Z', 'x')",
        (session["id"],))
    conn.close()
    assert env.attend(BOB, session["id"]).status_code == 201


def test_re_marking_after_removal(env, setup):
    _, session = setup
    env.attend(ALICE, session["id"])
    conn = env.db()
    conn.execute("UPDATE attendance SET removed_at = 'x', removed_by = 'y'")
    conn.close()
    assert env.attend(ALICE, session["id"]).status_code == 201
    assert len(records(env)) == 1 and len(records(env, active_only=False)) == 2


def test_session_deleted_between_scan_and_check_in(env, setup):
    organiser, session = setup
    client = env.scan_and_sign_in(CAROL, session["id"])
    organiser.delete(f"/api/sessions/{session['id']}")
    response = client.post("/api/check-in")
    assert response.status_code == 410 and response.json()["error"] == "expired"


def test_no_pending_scan(env, setup):
    response = env.sign_in(ALICE).post("/api/check-in")
    assert response.status_code == 404 and response.json()["error"] == "no_scan"


def test_not_signed_in_keeps_pending_scan(env, setup):
    _, session = setup
    client = env.client()
    env.scan(client, env.token(session["id"]))
    response = client.post("/api/check-in")
    assert response.status_code == 401 and response.json()["error"] == "not_signed_in"
    assert pending(env, client) is not None
    env.sign_in(ALICE, client, next="/check-in")
    assert client.post("/api/check-in").status_code == 201


def test_rule_order_code_invalid_at_scan_beats_duplicate(env, setup):
    """A pending scan whose code was not valid at scan time answers 'expired' even for a duplicate."""
    organiser, session = setup
    env.attend(ALICE, session["id"])
    client = env.sign_in(ALICE)
    env.scan(client, env.token(session["id"]))
    conn = env.db()  # simulate a code revoked before the recorded scan time
    conn.execute("UPDATE qr_codes SET revoked_at = created_at")
    conn.close()
    assert client.post("/api/check-in").json()["error"] == "expired"


def test_pending_scan_cleared_after_success(env, setup):
    _, session = setup
    client = env.scan_and_sign_in(ALICE, session["id"])
    client.post("/api/check-in")
    assert pending(env, client) is None
    assert client.post("/api/check-in").json()["error"] == "no_scan"


def test_get_check_in_reports_duplicate(env, setup):
    _, session = setup
    env.attend(ALICE, session["id"])
    client = env.scan_and_sign_in(ALICE, session["id"])
    response = client.get("/api/check-in")
    assert response.status_code == 409 and response.json()["error"] == "already_marked"
