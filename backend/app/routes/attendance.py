"""A session's attendance: the list, manual entries, removal and the CSV file (ATT-1 to ATT-4)."""
import sqlite3

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from .. import clock, csv_export, errors, identity, rules
from ..auth import User, current_user, get_conn
from .sessions import load_session

router = APIRouter()


def expected_emails(conn, session_id: int) -> set[str] | None:
    emails = {r["email"] for r in conn.execute(
        "SELECT email FROM expected_attendees WHERE session_id = ?", (session_id,))}
    return emails or None


def entry(row, expected: set[str] | None) -> dict:
    return {
        "id": row["id"], "name": row["name"], "email": row["email"], "organisation": row["organisation"],
        "recorded_at": row["recorded_at"], "source": row["source"],
        "location_checked": bool(row["location_checked"]), "added_by": row["added_by"],
        "on_list": None if expected is None else (row["match_email"] in expected),
        "removed_at": row["removed_at"], "removed_by": row["removed_by"],
    }


def attendance_lists(conn, session_id: int) -> dict:
    expected = expected_emails(conn, session_id)
    rows = conn.execute(
        "SELECT * FROM attendance WHERE session_id = ? ORDER BY recorded_at, id", (session_id,)
    ).fetchall()
    present = [entry(r, expected) for r in rows if r["removed_at"] is None]
    removed = [entry(r, expected) for r in rows if r["removed_at"] is not None]
    present_emails = {r["match_email"] for r in rows if r["removed_at"] is None and r["match_email"]}
    missing = sorted(expected - present_emails) if expected else []
    return {
        "present": present,
        "removed": removed,
        "missing": missing,
        "counts": {
            "present": len(present),
            "removed": len(removed),
            "expected": len(expected) if expected else None,
            "expected_present": len(expected & present_emails) if expected else 0,
            "missing": len(missing),
            "not_on_list": sum(1 for p in present if p["on_list"] is False),
        },
    }


@router.get("/api/sessions/{session_id}/attendance")
def list_attendance(session_id: int, user: User = Depends(current_user), conn=Depends(get_conn)):
    load_session(conn, session_id, user)
    return attendance_lists(conn, session_id)


# ---------- Manual entries, removal and CSV (ATT-2 to ATT-4) ----------

class ManualIn(BaseModel):
    name: str
    email: str
    organisation: str | None = None


@router.post("/api/sessions/{session_id}/attendance", status_code=201)
def add_manually(session_id: int, body: ManualIn, user: User = Depends(current_user), conn=Depends(get_conn)):
    load_session(conn, session_id, user)
    fields = {}
    name = " ".join(body.name.split())
    email = identity.normalise_email(body.email)
    organisation = " ".join((body.organisation or "").split()) or None
    if not name:
        fields["name"] = "Enter the person's name."
    elif len(name) > rules.NAME_MAX:
        fields["name"] = f"Use {rules.NAME_MAX} characters or fewer."
    if email is None:
        fields["email"] = "Enter a work email address."
    if organisation and len(organisation) > rules.NAME_MAX:
        fields["organisation"] = f"Use {rules.NAME_MAX} characters or fewer."
    if fields:
        raise errors.invalid(fields)
    existing = conn.execute(
        "SELECT recorded_at FROM attendance WHERE session_id = ? AND removed_at IS NULL AND match_email = ?",
        (session_id, email),
    ).fetchone()
    if existing:
        raise errors.ApiError(409, "already_marked", f"{email} is already recorded.", recorded_at=existing["recorded_at"])
    try:
        cursor = conn.execute(
            "INSERT INTO attendance (session_id, source, name, email, match_email, organisation, recorded_at, added_by) "
            "VALUES (?, 'manual', ?, ?, ?, ?, ?, ?)",
            (session_id, name, email, email, organisation, clock.now_iso(), user.label),
        )
    except sqlite3.IntegrityError:
        raise errors.ApiError(409, "already_marked", f"{email} is already recorded.")
    row = conn.execute("SELECT * FROM attendance WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return entry(row, expected_emails(conn, session_id))


@router.delete("/api/sessions/{session_id}/attendance/{record_id}", status_code=204)
def remove_entry(session_id: int, record_id: int, user: User = Depends(current_user), conn=Depends(get_conn)):
    load_session(conn, session_id, user)
    cursor = conn.execute(
        "UPDATE attendance SET removed_at = ?, removed_by = ? WHERE id = ? AND session_id = ? AND removed_at IS NULL",
        (clock.now_iso(), user.label, record_id, session_id),
    )
    if cursor.rowcount == 0:
        raise errors.not_found()
    return Response(status_code=204)


@router.get("/api/sessions/{session_id}/attendance.csv")
def download_csv(session_id: int, user: User = Depends(current_user), conn=Depends(get_conn)):
    session = load_session(conn, session_id, user)
    content = csv_export.build_csv(session, attendance_lists(conn, session_id))
    return Response(
        content=content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{csv_export.file_name(session)}"',
                 "Cache-Control": "no-store"},
    )
