"""Expected attendee list (EXP-1 to EXP-3) and attendee history (HIS-1)."""
import pytest

from app.routes.expected import extract_emails

from .conftest import ALICE, BOB, CAROL


def test_extract_from_pasted_text_with_mixed_separators():
    text = "Alice@Fabrikam.com, bob@fabrikam.com; carol@tailspintoys.com\n\talice@fabrikam.com   dan@x.org"
    emails, invalid = extract_emails([text])
    assert emails == ["alice@fabrikam.com", "bob@fabrikam.com", "carol@tailspintoys.com", "dan@x.org"]
    assert invalid == []


def test_extract_from_csv_text_ignores_headers_and_names():
    csv_text = 'Name,Email\r\n"Sam Lee",sam.lee@contoso.com\r\n"Ana Ruiz",<ana@fabrikam.com>\r\nBroken,bad@@x\r\nNo Domain,joe@\r\n'
    emails, invalid = extract_emails([csv_text])
    assert emails == ["ana@fabrikam.com", "sam.lee@contoso.com"]
    assert invalid == ["bad@@x", "joe@"]


def test_extract_empty():
    assert extract_emails(["", "   "]) == ([], [])


@pytest.fixture
def setup(env):
    organiser = env.organiser_client()
    session = env.create_session(organiser)
    env.new_qr(organiser, session["id"])
    return organiser, session


def put(client, session_id, *entries):
    return client.put(f"/api/sessions/{session_id}/expected", json={"emails": list(entries)})


def test_save_replaces_whole_list(env, setup):
    organiser, session = setup
    assert put(organiser, session["id"], "a@x.com b@x.com oops@").json() == {"saved": 2, "invalid": ["oops@"]}
    assert put(organiser, session["id"], "c@x.com").json()["saved"] == 1
    assert organiser.get(f"/api/sessions/{session['id']}/expected").json() == {"emails": ["c@x.com"]}


def test_list_limit(env, setup):
    organiser, session = setup
    emails = [f"p{i}@x.com" for i in range(2000)]
    assert put(organiser, session["id"], "\n".join(emails)).json()["saved"] == 2000
    response = put(organiser, session["id"], "\n".join(emails + ["one.more@x.com"]))
    assert response.status_code == 422 and "2,000" in response.json()["fields"]["emails"]
    assert len(organiser.get(f"/api/sessions/{session['id']}/expected").json()["emails"]) == 2000


def test_missing_not_on_list_and_counts(env, setup):
    organiser, session = setup
    put(organiser, session["id"], "alice@fabrikam.com, bob@fabrikam.com, manual@x.com, zed@x.com")
    env.attend(ALICE, session["id"])
    env.attend(CAROL, session["id"])  # not on the list
    organiser.post(f"/api/sessions/{session['id']}/attendance", json={"name": "M", "email": "Manual@x.com"})
    body = organiser.get(f"/api/sessions/{session['id']}/attendance").json()
    assert body["missing"] == ["bob@fabrikam.com", "zed@x.com"]
    on_list = {e["name"]: e["on_list"] for e in body["present"]}
    assert on_list == {"Alice Attendee": True, "Carol Attendee": False, "M": True}
    assert body["counts"] == {"present": 3, "removed": 0, "expected": 4, "expected_present": 2,
                              "missing": 2, "not_on_list": 1}
    summary = organiser.get(f"/api/sessions/{session['id']}").json()
    assert (summary["expected_count"], summary["expected_present_count"]) == (4, 2)


def test_scan_without_verified_email_does_not_match_list(env, setup):
    organiser, session = setup
    put(organiser, session["id"], "bob@fabrikam.com")
    env.graph.fail = True
    env.attend(BOB, session["id"])
    body = organiser.get(f"/api/sessions/{session['id']}/attendance").json()
    assert body["missing"] == ["bob@fabrikam.com"] and body["present"][0]["on_list"] is False


def test_empty_list_means_no_list(env, setup):
    organiser, session = setup
    put(organiser, session["id"], "a@x.com")
    put(organiser, session["id"], "")
    body = organiser.get(f"/api/sessions/{session['id']}/attendance").json()
    assert body["counts"]["expected"] is None and body["missing"] == []


# ---------- History ----------

def test_history_newest_first_with_manual_matches_and_without_removed(env):
    organiser = env.organiser_client()
    first = env.create_session(organiser, title="First")
    second = env.create_session(organiser, title="Second")
    third = env.create_session(organiser, title="Third")
    for s in (first, second, third):
        env.new_qr(organiser, s["id"])
    env.attend(ALICE, first["id"])
    env.clock.advance(minutes=1)
    organiser.post(f"/api/sessions/{second['id']}/attendance", json={"name": "Alice", "email": "alice@fabrikam.com"})
    env.clock.advance(minutes=1)
    env.attend(ALICE, third["id"])
    record = organiser.get(f"/api/sessions/{third['id']}/attendance").json()["present"][0]
    organiser.delete(f"/api/sessions/{third['id']}/attendance/{record['id']}")

    history = env.sign_in(ALICE).get("/api/me/attendance").json()["attended"]
    assert [h["session"]["title"] for h in history] == ["Second", "First"]
    assert history[0]["session"]["time_zone"] == "Europe/London"


def test_history_ignores_other_peoples_records(env):
    organiser = env.organiser_client()
    s = env.create_session(organiser)
    env.new_qr(organiser, s["id"])
    env.attend(BOB, s["id"])
    assert env.sign_in(ALICE).get("/api/me/attendance").json() == {"attended": []}
