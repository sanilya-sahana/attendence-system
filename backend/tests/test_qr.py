"""QR codes (QR-1 to QR-5, LOC-1)."""
import re
from datetime import datetime, timedelta, timezone

import pytest

from app import clock, qr

from .conftest import BASE


@pytest.mark.parametrize("minutes,status", [(0, 422), (1, 201), (1440, 201), (1441, 422), (-5, 422)])
def test_lifetime_limits(env, minutes, status):
    client = env.organiser_client()
    s = env.create_session(client)
    assert client.post(f"/api/sessions/{s['id']}/qr", json={"minutes": minutes}).status_code == status


def test_default_lifetime_is_ten_minutes(env):
    client = env.organiser_client()
    s = env.create_session(client)
    body = client.post(f"/api/sessions/{s['id']}/qr", json={}).json()
    assert body["expires_at"].startswith("2027-01-12T09:10:00")


def test_new_code_cancels_old_one(env):
    client = env.organiser_client()
    s = env.create_session(client)
    env.new_qr(client, s["id"])
    old = env.token(s["id"])
    env.clock.advance(minutes=1)
    env.new_qr(client, s["id"])
    new = env.token(s["id"])
    assert old != new
    assert env.scan(env.client(), old).headers["location"] == "/check-in?error=expired"
    assert env.scan(env.client(), new).headers["location"].startswith("/auth/login")


def test_stop_code(env):
    client = env.organiser_client()
    s = env.create_session(client)
    env.new_qr(client, s["id"])
    assert client.delete(f"/api/sessions/{s['id']}/qr").status_code == 204
    assert client.get(f"/api/sessions/{s['id']}/qr").json()["error"] == "no_active_qr"
    assert env.scan(env.client(), env.token(s["id"])).headers["location"] == "/check-in?error=expired"


def test_get_current_code_and_404_after_expiry(env):
    client = env.organiser_client()
    s = env.create_session(client)
    created = env.new_qr(client, s["id"], minutes=5)
    again = client.get(f"/api/sessions/{s['id']}/qr").json()
    assert again["svg"] == created["svg"] and again["expires_at"] == created["expires_at"]
    env.clock.advance(minutes=5)
    response = client.get(f"/api/sessions/{s['id']}/qr")
    assert response.status_code == 404 and response.json()["error"] == "no_active_qr"


def code(created, expires, revoked=None):
    return {"created_at": clock.iso(created), "expires_at": clock.iso(expires),
            "revoked_at": clock.iso(revoked) if revoked else None}


def test_validity_edges():
    t0 = datetime(2027, 1, 12, 9, 0, tzinfo=timezone.utc)
    c = code(t0, t0 + timedelta(minutes=10))
    assert qr.is_valid_at(c, t0)
    assert not qr.is_valid_at(c, t0 - timedelta(seconds=1))
    assert qr.is_valid_at(c, t0 + timedelta(minutes=10) - timedelta(seconds=1))
    assert not qr.is_valid_at(c, t0 + timedelta(minutes=10))
    stopped = code(t0, t0 + timedelta(minutes=10), revoked=t0 + timedelta(minutes=3))
    assert qr.is_valid_at(stopped, t0 + timedelta(minutes=2, seconds=59))
    assert not qr.is_valid_at(stopped, t0 + timedelta(minutes=3))


def test_tokens_are_22_url_safe_characters_and_unique():
    tokens = {qr.new_token() for _ in range(1000)}
    assert len(tokens) == 1000
    assert all(re.fullmatch(r"[A-Za-z0-9_-]{22}", t) for t in tokens)


def test_svg_encodes_the_link(env):
    client = env.organiser_client()
    s = env.create_session(client)
    body = env.new_qr(client, s["id"])
    link = f"{BASE}/s/{env.token(s['id'])}"
    assert body["svg"] == qr.svg_data_uri(link)
    assert body["svg"].startswith("data:image/svg+xml")


def test_svg_matches_segno_reference():
    import segno
    link = "https://attendance.test/s/AAAAAAAAAAAAAAAAAAAAAA"
    reference = segno.make_qr(link, error="m", boost_error=False)
    assert qr.svg_data_uri(link) == reference.svg_data_uri(border=4, dark="#000", light="#fff", omitsize=True)
    assert reference.error == "M"


def test_attendee_cannot_generate(env):
    owner = env.organiser_client()
    s = env.create_session(owner)
    from .conftest import ALICE
    assert env.sign_in(ALICE).post(f"/api/sessions/{s['id']}/qr", json={"minutes": 10}).status_code == 403
