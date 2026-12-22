"""Location check (LOC-1 to LOC-4): the server never accepts an out-of-range scan."""
import logging
import math

import pytest

from app.location import EARTH_RADIUS_M, distance_m

from .conftest import ALICE

ORIGIN = (51.507400, -0.127800)  # organiser's position


def north(metres: float) -> tuple[float, float]:
    """A point this many metres north of the organiser."""
    return ORIGIN[0] + math.degrees(metres / EARTH_RADIUS_M), ORIGIN[1]


def pos(lat_lon, accuracy=20.0) -> dict:
    return {"latitude": lat_lon[0], "longitude": lat_lon[1], "accuracy_m": accuracy}


@pytest.fixture
def located(env):
    organiser = env.organiser_client()
    session = env.create_session(organiser, location_check=True)
    env.new_qr(organiser, session["id"], **pos(ORIGIN))
    return organiser, session


def records(env):
    conn = env.db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM attendance")]
    conn.close()
    return rows


# ---------- Distance ----------

def test_haversine_known_distances():
    assert distance_m(0, 0, 0, 0) == 0
    # One degree of latitude on this sphere
    assert distance_m(0, 0, 1, 0) == pytest.approx(111_195.08, abs=0.5)
    # London to Paris, about 343.5 km
    assert distance_m(51.5074, -0.1278, 48.8566, 2.3522) == pytest.approx(343_500, rel=0.005)
    assert distance_m(*ORIGIN, *north(199)) == pytest.approx(199, abs=0.01)


# ---------- Attendee (rules 6 to 8) ----------

def test_199_m_accepted_and_record_shows_location_passed(env, located):
    organiser, session = located
    response = env.attend(ALICE, session["id"], **pos(north(199)))
    assert response.status_code == 201
    entry = organiser.get(f"/api/sessions/{session['id']}/attendance").json()["present"][0]
    assert entry["location_checked"] is True


def test_201_m_refused(env, located):
    _, session = located
    response = env.attend(ALICE, session["id"], **pos(north(201)))
    assert response.status_code == 403 and response.json()["error"] == "out_of_range"
    assert records(env) == []


@pytest.mark.parametrize("accuracy,status", [(100.0, 201), (100.1, 422)])
def test_accuracy_limit(env, located, accuracy, status):
    _, session = located
    response = env.attend(ALICE, session["id"], **pos(north(10), accuracy))
    assert response.status_code == status
    if status == 422:
        assert response.json()["error"] == "location_imprecise"


@pytest.mark.parametrize("partial", [{}, {"latitude": 51.5, "longitude": -0.12}, {"accuracy_m": 10}])
def test_missing_position_keeps_pending_scan_so_try_again_works(env, located, partial):
    _, session = located
    client = env.scan_and_sign_in(ALICE, session["id"])
    response = client.post("/api/check-in", json=partial)
    assert response.status_code == 422 and response.json()["error"] == "location_required"
    assert client.get("/api/check-in").json()["location_required"] is True
    assert client.post("/api/check-in", json=pos(north(50))).status_code == 201


def test_out_of_range_then_closer_within_window(env, located):
    _, session = located
    client = env.scan_and_sign_in(ALICE, session["id"])
    assert client.post("/api/check-in", json=pos(north(500))).status_code == 403
    env.clock.advance(minutes=3)
    assert client.post("/api/check-in", json=pos(north(100))).status_code == 201


def test_position_ignored_when_code_does_not_need_it(env):
    organiser = env.organiser_client()
    session = env.create_session(organiser)
    env.new_qr(organiser, session["id"])
    assert env.attend(ALICE, session["id"], **pos((0.0, 0.0))).status_code == 201
    assert records(env)[0]["location_checked"] == 0


def test_code_setting_wins_over_session_setting(env, located):
    """Turning the check off on the session does not change a code already issued (SES-3)."""
    organiser, session = located
    organiser.patch(f"/api/sessions/{session['id']}", json={
        "title": session["title"], "starts_at": "2027-01-12T09:00", "ends_at": "2027-01-12T10:30",
        "time_zone": "Europe/London", "location_check": False})
    response = env.attend(ALICE, session["id"])
    assert response.json()["error"] == "location_required"


def test_duplicate_out_of_range_answers_already_marked(env, located):
    _, session = located
    env.attend(ALICE, session["id"], **pos(north(10)))
    response = env.attend(ALICE, session["id"], **pos(north(5000)))
    assert response.status_code == 409 and response.json()["error"] == "already_marked"


def test_bad_coordinates_rejected(env, located):
    _, session = located
    client = env.scan_and_sign_in(ALICE, session["id"])
    response = client.post("/api/check-in", json={"latitude": 91, "longitude": 0, "accuracy_m": 5})
    assert response.status_code == 422 and response.json()["error"] == "invalid_input"


# ---------- Privacy (LOC-4) ----------

def test_no_attendee_coordinates_stored_or_logged(env, located, caplog):
    _, session = located
    caplog.set_level(logging.INFO)
    far = north(1234.5)
    env.attend(ALICE, session["id"], **pos(far))
    near = north(12.3456)
    env.attend(ALICE, session["id"], **pos(near))
    conn = env.db()
    dump = "\n".join(conn.iterdump())
    conn.close()
    for value in (far[0], near[0]):
        assert f"{value}"[:8] not in dump
    log_text = caplog.text
    assert "location refused: reason=out_of_range accuracy_m=20 distance_m=1250" in log_text
    assert f"{far[0]}"[:6] not in log_text and "51.5" not in log_text


def test_organiser_position_deleted_with_session(env, located):
    organiser, session = located
    organiser.delete(f"/api/sessions/{session['id']}")
    conn = env.db()
    assert conn.execute("SELECT COUNT(*) FROM qr_codes").fetchone()[0] == 0
    conn.close()


# ---------- Organiser (LOC-1) ----------

def test_organiser_position_required(env):
    organiser = env.organiser_client()
    session = env.create_session(organiser, location_check=True)
    url = f"/api/sessions/{session['id']}/qr"
    missing = organiser.post(url, json={"minutes": 10})
    assert missing.status_code == 422 and missing.json()["error"] == "location_unavailable"
    imprecise = organiser.post(url, json={"minutes": 10, **pos(ORIGIN, 150)})
    assert imprecise.status_code == 422 and imprecise.json()["error"] == "location_imprecise"
    ok = organiser.post(url, json={"minutes": 10, **pos(ORIGIN, 30)})
    assert ok.status_code == 201 and ok.json()["location_required"] is True
    conn = env.db()
    row = conn.execute("SELECT latitude, longitude, accuracy_m FROM qr_codes").fetchone()
    conn.close()
    assert tuple(row) == (ORIGIN[0], ORIGIN[1], 30.0)


def test_organiser_position_not_stored_without_check(env):
    organiser = env.organiser_client()
    session = env.create_session(organiser)
    env.new_qr(organiser, session["id"], **pos(ORIGIN))
    conn = env.db()
    row = conn.execute("SELECT latitude, location_required FROM qr_codes").fetchone()
    conn.close()
    assert row["latitude"] is None and row["location_required"] == 0
