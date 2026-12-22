"""Sessions (SES-1 to SES-5)."""
import pytest

from .conftest import ADMIN, ALICE, OTHER_ORGANISER, OWNER


def test_create_converts_local_time_to_utc(env):
    client = env.organiser_client()
    winter = env.create_session(client, starts_at="2027-01-12T09:00", ends_at="2027-01-12T10:30")
    summer = env.create_session(client, starts_at="2027-07-01T09:00", ends_at="2027-07-01T10:00")
    assert winter["starts_at"].startswith("2027-01-12T09:00:00") and winter["ends_at"].startswith("2027-01-12T10:30")
    assert summer["starts_at"].startswith("2027-07-01T08:00:00")  # British Summer Time
    assert summer["time_zone"] == "Europe/London"


def test_other_time_zone(env):
    s = env.create_session(env.organiser_client(), time_zone="Asia/Kolkata",
                           starts_at="2027-01-12T10:00", ends_at="2027-01-12T11:00")
    assert s["starts_at"].startswith("2027-01-12T04:30:00")


@pytest.mark.parametrize("title,ok", [("", False), ("   ", False), ("A", True), ("x" * 120, True), ("x" * 121, False)])
def test_title_length(env, title, ok):
    client = env.organiser_client()
    response = client.post("/api/sessions", json={
        "title": title, "starts_at": "2027-01-12T09:00", "ends_at": "2027-01-12T10:00", "time_zone": "UTC"})
    assert response.status_code == (201 if ok else 422)
    if not ok:
        assert "title" in response.json()["fields"]


@pytest.mark.parametrize("ends", ["2027-01-12T09:00", "2027-01-12T08:59"])
def test_end_must_be_after_start(env, ends):
    response = env.organiser_client().post("/api/sessions", json={
        "title": "T", "starts_at": "2027-01-12T09:00", "ends_at": ends, "time_zone": "UTC"})
    assert response.status_code == 422
    assert response.json()["fields"]["ends_at"] == "The end must be after the start."


def test_unknown_time_zone(env):
    response = env.organiser_client().post("/api/sessions", json={
        "title": "T", "starts_at": "2027-01-12T09:00", "ends_at": "2027-01-12T10:00", "time_zone": "Mars/Base"})
    assert response.status_code == 422
    assert "time_zone" in response.json()["fields"]


def test_bad_date_text(env):
    response = env.organiser_client().post("/api/sessions", json={
        "title": "T", "starts_at": "tomorrow", "ends_at": "2027-01-12T10:00", "time_zone": "UTC"})
    assert response.status_code == 422
    assert "starts_at" in response.json()["fields"]


def test_attendee_cannot_create(env):
    response = env.sign_in(ALICE).post("/api/sessions", json={
        "title": "T", "starts_at": "2027-01-12T09:00", "ends_at": "2027-01-12T10:00", "time_zone": "UTC"})
    assert response.status_code == 403


def test_list_groups(env):
    client = env.organiser_client()
    # The clock is 2027-01-12 09:00 UTC.
    past_old = env.create_session(client, title="Past old", starts_at="2027-01-05T09:00", ends_at="2027-01-05T10:00")
    past_new = env.create_session(client, title="Past new", starts_at="2027-01-11T09:00", ends_at="2027-01-11T10:00")
    later = env.create_session(client, title="Later", starts_at="2027-01-20T09:00", ends_at="2027-01-20T10:00")
    soon = env.create_session(client, title="Soon", starts_at="2027-01-12T08:30", ends_at="2027-01-12T11:00")
    live_past = env.create_session(client, title="Live but past", starts_at="2027-01-01T09:00", ends_at="2027-01-01T10:00")
    env.new_qr(client, live_past["id"], minutes=30)
    env.new_qr(client, later["id"], minutes=5)

    groups = client.get("/api/sessions").json()
    assert [s["title"] for s in groups["live"]] == ["Later", "Live but past"]  # soonest expiry first
    assert [s["title"] for s in groups["upcoming"]] == ["Soon"]
    assert [s["title"] for s in groups["past"]] == ["Past new", "Past old"]
    assert groups["live"][0]["active_qr_expires_at"].startswith("2027-01-12T09:05")


def test_list_expiry_only_while_valid(env):
    client = env.organiser_client()
    s = env.create_session(client)
    env.new_qr(client, s["id"], minutes=10)
    env.clock.advance(minutes=10)
    groups = client.get("/api/sessions").json()
    assert groups["live"] == []
    assert groups["upcoming"][0]["active_qr_expires_at"] is None


def test_list_counts_only_present(env):
    client = env.organiser_client()
    s = env.create_session(client)
    env.new_qr(client, s["id"])
    env.attend(ALICE, s["id"])
    env.attend(OTHER_ORGANISER, s["id"])
    conn = env.db()
    conn.execute("UPDATE attendance SET removed_at = '2027-01-12T09:01:00.000000Z' WHERE name = 'Alice Attendee'")
    conn.close()
    assert client.get("/api/sessions").json()["live"][0]["present_count"] == 1


def test_mine_and_all(env):
    owner = env.organiser_client(OWNER)
    other = env.organiser_client(OTHER_ORGANISER)
    env.create_session(owner, title="Owner's")
    env.create_session(other, title="Other's")
    assert [s["title"] for s in owner.get("/api/sessions").json()["upcoming"]] == ["Owner's"]
    assert owner.get("/api/sessions?scope=all").status_code == 403
    admin = env.sign_in(ADMIN)
    all_titles = {s["title"] for s in admin.get("/api/sessions?scope=all").json()["upcoming"]}
    assert all_titles == {"Owner's", "Other's"}
    assert admin.get("/api/sessions?scope=all").json()["upcoming"][0]["owner_name"]


def test_edit(env):
    client = env.organiser_client()
    s = env.create_session(client)
    response = client.patch(f"/api/sessions/{s['id']}", json={
        "title": "Renamed", "starts_at": "2027-02-01T14:00", "ends_at": "2027-02-01T15:00",
        "time_zone": "Europe/Paris", "location_check": True})
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Renamed" and body["location_check"] is True
    assert body["starts_at"].startswith("2027-02-01T13:00")


def test_location_setting_change_applies_to_next_code(env):
    client = env.organiser_client()
    s = env.create_session(client)
    first = env.new_qr(client, s["id"])
    client.patch(f"/api/sessions/{s['id']}", json={
        "title": s["title"], "starts_at": "2027-01-12T09:00", "ends_at": "2027-01-12T10:30",
        "time_zone": "Europe/London", "location_check": True})
    assert first["location_required"] is False
    assert client.get(f"/api/sessions/{s['id']}/qr").json()["location_required"] is False
    second = env.new_qr(client, s["id"], latitude=51.5, longitude=-0.12, accuracy_m=20)
    assert second["location_required"] is True


def test_delete_removes_everything(env):
    client = env.organiser_client()
    s = env.create_session(client)
    env.new_qr(client, s["id"])
    env.attend(ALICE, s["id"])
    conn = env.db()
    conn.execute("INSERT INTO expected_attendees (session_id, email) VALUES (?, 'x@fabrikam.com')", (s["id"],))
    conn.close()
    assert client.delete(f"/api/sessions/{s['id']}").status_code == 204
    conn = env.db()
    for table in ("sessions", "qr_codes", "attendance", "expected_attendees"):
        assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0, table
    conn.close()
    assert client.get(f"/api/sessions/{s['id']}").status_code == 404
