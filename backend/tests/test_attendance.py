"""Attendance list, manual entries and removal (ATT-1, ATT-3, ATT-4)."""
import pytest

from .conftest import ALICE, BOB, CAROL


@pytest.fixture
def setup(env):
    organiser = env.organiser_client()
    session = env.create_session(organiser)
    env.new_qr(organiser, session["id"])
    return organiser, session


def add(client, session_id, **body):
    return client.post(f"/api/sessions/{session_id}/attendance", json=body)


def test_list_in_recorded_order_with_details(env, setup):
    organiser, session = setup
    env.attend(BOB, session["id"])
    env.clock.advance(minutes=1)
    env.attend(ALICE, session["id"])
    env.clock.advance(minutes=1)
    add(organiser, session["id"], name="Carol Manual", email="carol@tailspintoys.com")
    body = organiser.get(f"/api/sessions/{session['id']}/attendance").json()
    assert [e["name"] for e in body["present"]] == ["Bob Attendee", "Alice Attendee", "Carol Manual"]
    assert [e["source"] for e in body["present"]] == ["scan", "scan", "manual"]
    assert body["present"][0]["organisation"] == "Fabrikam Inc"
    assert body["present"][0]["location_checked"] is False
    assert body["counts"]["present"] == 3 and body["counts"]["expected"] is None
    assert all(e["on_list"] is None for e in body["present"])


def test_manual_add_records_who_and_when(env, setup):
    organiser, session = setup
    env.clock.advance(minutes=5)
    response = add(organiser, session["id"], name=" Ana  Ruiz ", email="Ana.Ruiz@Fabrikam.com", organisation="Fabrikam Inc")
    assert response.status_code == 201
    entry = response.json()
    assert entry["name"] == "Ana Ruiz" and entry["email"] == "ana.ruiz@fabrikam.com"
    assert entry["source"] == "manual" and entry["added_by"] == "Olu Owner <olu@contoso.com>"
    assert entry["recorded_at"].startswith("2027-01-12T09:05")


def test_manual_add_organisation_optional(env, setup):
    organiser, session = setup
    assert add(organiser, session["id"], name="No Org", email="x@y.com").json()["organisation"] is None


@pytest.mark.parametrize("body,field", [
    ({"name": "", "email": "a@b.com"}, "name"),
    ({"name": "A", "email": "not an email"}, "email"),
    ({"name": "A" * 201, "email": "a@b.com"}, "name"),
])
def test_manual_add_validation(env, setup, body, field):
    organiser, session = setup
    response = add(organiser, session["id"], **body)
    assert response.status_code == 422 and field in response.json()["fields"]


def test_manual_duplicate_email_refused(env, setup):
    organiser, session = setup
    add(organiser, session["id"], name="Ana", email="ana@fabrikam.com")
    response = add(organiser, session["id"], name="Ana again", email="ANA@fabrikam.com")
    assert response.status_code == 409 and response.json()["error"] == "already_marked"


def test_manual_add_refused_when_person_already_scanned(env, setup):
    organiser, session = setup
    env.attend(ALICE, session["id"])
    response = add(organiser, session["id"], name="Alice", email="alice@fabrikam.com")
    assert response.status_code == 409


def test_scan_after_manual_entry_counts_as_recorded(env, setup):
    organiser, session = setup
    add(organiser, session["id"], name="Alice", email="alice@fabrikam.com")
    assert env.attend(ALICE, session["id"]).json()["error"] == "already_marked"


def test_removal_kept_with_who_and_when_and_not_counted(env, setup):
    organiser, session = setup
    env.attend(ALICE, session["id"])
    record_id = organiser.get(f"/api/sessions/{session['id']}/attendance").json()["present"][0]["id"]
    env.clock.advance(minutes=3)
    assert organiser.delete(f"/api/sessions/{session['id']}/attendance/{record_id}").status_code == 204
    body = organiser.get(f"/api/sessions/{session['id']}/attendance").json()
    assert body["present"] == [] and body["counts"]["present"] == 0 and body["counts"]["removed"] == 1
    removed = body["removed"][0]
    assert removed["removed_by"] == "Olu Owner <olu@contoso.com>" and removed["removed_at"].startswith("2027-01-12T09:03")
    assert organiser.delete(f"/api/sessions/{session['id']}/attendance/{record_id}").status_code == 404


def test_removal_needs_matching_session(env, setup):
    organiser, session = setup
    other = env.create_session(organiser, title="Other")
    env.attend(ALICE, session["id"])
    record_id = organiser.get(f"/api/sessions/{session['id']}/attendance").json()["present"][0]["id"]
    assert organiser.delete(f"/api/sessions/{other['id']}/attendance/{record_id}").status_code == 404


def test_manual_entry_can_be_re_added_after_removal(env, setup):
    organiser, session = setup
    entry = add(organiser, session["id"], name="Carol", email="carol@tailspintoys.com").json()
    organiser.delete(f"/api/sessions/{session['id']}/attendance/{entry['id']}")
    assert add(organiser, session["id"], name="Carol", email="carol@tailspintoys.com").status_code == 201
    assert env.attend(CAROL, session["id"]).status_code == 409
