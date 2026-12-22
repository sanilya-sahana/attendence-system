"""CSV export (ATT-2, EXP-3, spec 3.9)."""
import csv
import io

import pytest

from app.csv_export import file_name, safe_cell

from .conftest import ALICE, BOB


@pytest.fixture
def setup(env):
    organiser = env.organiser_client()
    session = env.create_session(organiser, title="Quarterly safety briefing!", time_zone="Europe/Paris",
                                 starts_at="2027-01-12T23:30", ends_at="2027-01-12T23:59")
    env.new_qr(organiser, session["id"])
    return organiser, session


def download(client, session_id):
    response = client.get(f"/api/sessions/{session_id}/attendance.csv")
    assert response.status_code == 200
    return response


def test_csv_format_and_rows(env, setup):
    organiser, session = setup
    env.attend(BOB, session["id"])  # 09:00 UTC = 10:00 Paris
    env.clock.advance(minutes=4)
    organiser.post(f"/api/sessions/{session['id']}/attendance",
                   json={"name": "=HYPERLINK(\"x\")", "email": "ana@fabrikam.com", "organisation": "+Org"})
    env.attend(ALICE, session["id"])
    alice_id = [e for e in organiser.get(f"/api/sessions/{session['id']}/attendance").json()["present"]
                if e["name"] == "Alice Attendee"][0]["id"]
    env.clock.advance(minutes=1)
    organiser.delete(f"/api/sessions/{session['id']}/attendance/{alice_id}")

    response = download(organiser, session["id"])
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"] == 'attachment; filename="attendance-2027-01-12-quarterly-safety-briefing.csv"'
    raw = response.content
    assert raw.startswith("\ufeff".encode())
    text = raw.decode("utf-8-sig")
    assert "\r\n" in text and text.count("\n") == text.count("\r\n")
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0] == ["Name", "Email", "Organisation", "Status", "Recorded at", "Time zone", "How recorded",
                       "Added by", "Location check", "On expected list", "Removed by", "Removed at"]
    assert rows[1] == ["Bob Attendee", "bob@fabrikam.com", "Fabrikam Inc", "Present", "2027-01-12 10:00",
                       "Europe/Paris", "Scan", "", "Not checked", "", "", ""]
    assert rows[2][:4] == ["'=HYPERLINK(\"x\")", "ana@fabrikam.com", "'+Org", "Present"]
    assert rows[2][6:8] == ["Added manually", "Olu Owner <olu@contoso.com>"]
    assert rows[3][0] == "Alice Attendee" and rows[3][3] == "Removed"
    assert rows[3][10:] == ["Olu Owner <olu@contoso.com>", "2027-01-12 10:05"]
    assert len(rows) == 4


def test_csv_with_expected_list(env, setup):
    organiser, session = setup
    conn = env.db()
    for email in ("bob@fabrikam.com", "zed@fabrikam.com"):
        conn.execute("INSERT INTO expected_attendees (session_id, email) VALUES (?, ?)", (session["id"], email))
    conn.close()
    env.attend(BOB, session["id"])
    env.attend(ALICE, session["id"])
    rows = list(csv.reader(io.StringIO(download(organiser, session["id"]).content.decode("utf-8-sig"))))
    by_name = {r[1]: r for r in rows[1:]}
    assert by_name["bob@fabrikam.com"][9] == "Yes"
    assert by_name["alice@fabrikam.com"][9] == "No"
    assert by_name["zed@fabrikam.com"][3] == "Missing" and by_name["zed@fabrikam.com"][9] == "Yes"
    assert rows[-1][1] == "zed@fabrikam.com"  # missing people come last


@pytest.mark.parametrize("value,expected", [
    ("=1+1", "'=1+1"), ("+1", "'+1"), ("-1", "'-1"), ("@SUM(A1)", "'@SUM(A1)"), ("\tx", "'\tx"),
    ("\rx", "'\rx"), ("Ana", "Ana"), ("", ""), (None, ""), ("a=b", "a=b"),
])
def test_formula_cells(value, expected):
    assert safe_cell(value) == expected


def test_file_name_uses_session_date_in_its_zone():
    session = {"starts_at": "2027-01-12T23:30:00.000000Z", "time_zone": "Asia/Tokyo", "title": "***"}
    assert file_name(session) == "attendance-2027-01-13-session.csv"
